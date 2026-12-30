"""BriefService: a workspace's audiences and briefs, and the draft of a brief from the seller's own words (P5-07).

Built like CatalogueService: units of work on the request's session, and the call to the AI between them, never inside.
"""

import logging
from collections.abc import Callable
from dataclasses import asdict, replace
from typing import Any

from app.ai.briefs import draft_prompt
from app.ai.playbook.loader import load_playbook
from app.ai.router import AiRequest, AiRouter, AiTask
from app.ai.schemas import BriefReply
from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.db.models import Audience, Brief, Product
from app.domain import events
from app.domain.briefs import (
    BriefDraft,
    BriefField,
    basic_draft,
    brief_problem,
    checked_draft,
    mentioned,
    questions_for,
)
from app.domain.catalog import CopySource, Currency
from app.domain.events import DomainEvent, Subject, SubjectType
from app.domain.generation import ProviderError
from app.domain.pagination import cut_page
from app.domain.profile_checks import check_product
from app.repositories import AudienceRepository, BriefRepository
from app.schemas.briefs import (
    AGES_MIXED_UP,
    AudienceCreate,
    AudienceListQuery,
    AudiencePage,
    AudienceRead,
    AudienceUpdate,
    BriefCreate,
    BriefDraftRead,
    BriefDraftRequest,
    BriefListQuery,
    BriefPage,
    BriefRead,
    BriefUpdate,
)
from app.services.catalogue import PRODUCT_ARCHIVED, editable_product, new_name, owned_product, unique_name
from app.services.text_checks import reject_bad_words
from app.services.uow import UnitOfWork
from app.services.workspaces import scope

AUDIENCE_NAME_TAKEN = "An audience with this name already exists"
AUDIENCE_ARCHIVED = "Audience is archived; restore it first"
BRIEF_ARCHIVED = "Brief is archived; restore it first"

logger = logging.getLogger(__name__)


class BriefService:
    """The audience and brief use cases for one request.

    Args:
        units: Opens a unit of work (one transaction, events published after commit).
        ai_router: Reads free words; when no provider can, plain rules do.
    """

    def __init__(self, units: Callable[[], UnitOfWork], ai_router: AiRouter) -> None:
        """Keep the request's resources."""
        self._units = units
        self._ai_router = ai_router

    # --- audiences -----------------------------------------------------------------------------------------------

    def create_audience(self, user_id: int, command: AudienceCreate) -> AudienceRead:
        """Create an audience in the workspace."""
        reject_bad_words("audience", command.name, command.interests)
        with self._units() as uow:
            audiences, workspace_id = AudienceRepository(uow.session), scope(uow, user_id)
            if audiences.name_taken(workspace_id, command.name):
                raise ConflictError(AUDIENCE_NAME_TAKEN)
            audience = audiences.add(workspace_id, Audience(**command.model_dump()))
            return _commit_audience(uow, audience, user_id, events.AUDIENCE_CREATED)

    def list_audiences(self, user_id: int, query: AudienceListQuery) -> AudiencePage:
        """One page of the workspace's audiences in creation order, archived ones only when asked."""
        with self._units() as uow:
            found = AudienceRepository(uow.session).list_page(
                scope(uow, user_id),
                include_archived=query.include_archived,
                after=query.cursor,
                limit=query.limit + 1,
            )
            audiences, next_cursor = cut_page(found, query.limit, lambda audience: audience.id)
            return AudiencePage(items=[AudienceRead.model_validate(one) for one in audiences], next_cursor=next_cursor)

    def get_audience(self, user_id: int, audience_id: int) -> AudienceRead:
        """One of the workspace's audiences."""
        with self._units() as uow:
            return AudienceRead.model_validate(_owned_audience(uow, scope(uow, user_id), audience_id))

    def update_audience(self, user_id: int, audience_id: int, command: AudienceUpdate) -> AudienceRead:
        """Change the fields of an audience that were sent."""
        changes = command.model_dump(exclude_unset=True)
        reject_bad_words("audience", changes.get("name"), changes.get("interests"))
        with self._units() as uow:
            audience = _editable_audience(uow, scope(uow, user_id), audience_id, lock=True)
            if changes.get("age_min", audience.age_min) > changes.get("age_max", audience.age_max):
                raise ValidationFailedError(AGES_MIXED_UP)
            name, audiences = new_name(changes, audience.name), AudienceRepository(uow.session)
            if name and audiences.name_taken(audience.workspace_id, name, exclude_id=audience.id):
                raise ConflictError(AUDIENCE_NAME_TAKEN)
            for field, value in changes.items():
                setattr(audience, field, value)
            return _commit_audience(uow, audience, user_id, events.AUDIENCE_UPDATED)

    def archive_audience(self, user_id: int, audience_id: int) -> AudienceRead:
        """Archive an audience: hidden from lists, kept for the briefs that use it."""
        with self._units() as uow:
            audience = _owned_audience(uow, scope(uow, user_id), audience_id)
            audience.is_archived = True
            return _commit_audience(uow, audience, user_id, events.AUDIENCE_ARCHIVED)

    def restore_audience(self, user_id: int, audience_id: int) -> AudienceRead:
        """Bring an archived audience back, unless an active one took its name meanwhile."""
        with self._units() as uow:
            audience, audiences = (
                _owned_audience(uow, scope(uow, user_id), audience_id),
                AudienceRepository(uow.session),
            )
            taken = audiences.name_taken(audience.workspace_id, audience.name, exclude_id=audience.id)
            if audience.is_archived and taken:
                raise ConflictError(AUDIENCE_NAME_TAKEN)
            audience.is_archived = False
            return _commit_audience(uow, audience, user_id, events.AUDIENCE_RESTORED)

    # --- briefs --------------------------------------------------------------------------------------------------

    def create_brief(self, user_id: int, command: BriefCreate) -> BriefRead:
        """Create a brief for a product that has what every ad needs: a photo and a price."""
        reject_bad_words("brief", command.offer_text, command.notes)
        with self._units() as uow:
            workspace_id = scope(uow, user_id)
            product = editable_product(uow, workspace_id, command.product_id)
            missing = [asdict(issue) for issue in check_product(product, product.brand) if issue.blocks]
            if missing:
                raise ValidationFailedError(
                    "The product is not ready for an ad. " + " ".join(issue["message"] for issue in missing),
                    details={"issues": missing},
                )
            audience = _chosen_audience(uow, workspace_id, command.audience_id)
            brief = Brief(**with_defaults(command.model_dump(), audience), product=product)
            _check_choices(brief)
            BriefRepository(uow.session).add(workspace_id, brief)
            return _commit_brief(uow, brief, user_id, events.BRIEF_CREATED)

    def list_briefs(self, user_id: int, query: BriefListQuery) -> BriefPage:
        """One page of the workspace's briefs in creation order, for one product when product_id is given."""
        with self._units() as uow:
            found = BriefRepository(uow.session).list_page(
                scope(uow, user_id),
                product_id=query.product_id,
                include_archived=query.include_archived,
                after=query.cursor,
                limit=query.limit + 1,
            )
            briefs, next_cursor = cut_page(found, query.limit, lambda brief: brief.id)
            return BriefPage(items=[BriefRead.model_validate(brief) for brief in briefs], next_cursor=next_cursor)

    def get_brief(self, user_id: int, brief_id: int) -> BriefRead:
        """One of the workspace's briefs."""
        with self._units() as uow:
            return BriefRead.model_validate(_owned_brief(uow, scope(uow, user_id), brief_id))

    def update_brief(self, user_id: int, brief_id: int, command: BriefUpdate) -> BriefRead:
        """Change the fields of a brief that were sent. A segment takes the place of an audience, and the reverse."""
        changes = command.model_dump(exclude_unset=True)
        reject_bad_words("brief", changes.get("offer_text"), changes.get("notes"))
        with self._units() as uow:
            brief = _owned_brief(uow, scope(uow, user_id), brief_id, lock=True)
            if brief.is_archived:
                raise ConflictError(BRIEF_ARCHIVED)
            if changes.get("segment"):
                changes["audience_id"] = None
            elif audience_id := changes.get("audience_id"):
                changes["segment"] = None
                if audience_id != brief.audience_id:  # an archived one may stay, but not be chosen
                    _chosen_audience(uow, brief.workspace_id, audience_id)
            for field, value in changes.items():
                setattr(brief, field, value)
            if brief.segment is None and brief.audience_id is None:
                brief.segment = load_playbook().defaults.segment
            _check_choices(brief)
            return _commit_brief(uow, brief, user_id, events.BRIEF_UPDATED)

    def archive_brief(self, user_id: int, brief_id: int) -> BriefRead:
        """Archive a brief: hidden from lists, nothing is lost."""
        with self._units() as uow:
            brief = _owned_brief(uow, scope(uow, user_id), brief_id)
            brief.is_archived = True
            return _commit_brief(uow, brief, user_id, events.BRIEF_ARCHIVED)

    def restore_brief(self, user_id: int, brief_id: int) -> BriefRead:
        """Bring an archived brief back, once its product is active."""
        with self._units() as uow:
            brief = _owned_brief(uow, scope(uow, user_id), brief_id)
            if brief.is_archived and brief.product.is_archived:
                raise ConflictError(PRODUCT_ARCHIVED)
            brief.is_archived = False
            return _commit_brief(uow, brief, user_id, events.BRIEF_RESTORED)

    # --- a draft from free words ---------------------------------------------------------------------------------

    def draft_brief(self, user_id: int, command: BriefDraftRequest) -> BriefDraftRead:
        """Fill in the form from the seller's words with one question to the AI, or with plain rules. Nothing is stored.

        Product and own audience are found by their names, here and not by the AI, which never gets the lists.
        """
        text = command.text
        reject_bad_words("description", text)
        with self._units() as uow:
            workspace_id, briefs = scope(uow, user_id), BriefRepository(uow.session)
            product_id = command.product_id or mentioned(text, briefs.product_names(workspace_id))
            product = owned_product(uow, workspace_id, product_id) if product_id else None
            audience_id = mentioned(text, AudienceRepository(uow.session).names(workspace_id))
            currency, has_price, has_discount = _prices(product)
        draft, source = self._read(text, currency)
        draft = replace(
            draft,
            product_id=product_id,
            audience_id=audience_id,
            segment=None if audience_id else draft.segment,
        )
        chosen = {BriefField.PRODUCT} if command.product_id else set()
        return BriefDraftRead(
            **draft.values(),
            inferred_fields=[field for field in draft.filled() if field not in chosen],
            questions=questions_for(draft, product_has_price=has_price, product_has_discount=has_discount),
            source=source,
        )

    def _read(self, text: str, currency: str) -> tuple[BriefDraft, str]:
        try:
            reply = self._ai_router.run(AiTask.BRIEF, AiRequest(draft_prompt(text)), BriefReply)
        except ProviderError as exc:
            logger.warning("No AI read the brief, plain rules did: %s", exc)
            return basic_draft(text, currency), CopySource.BASIC
        return checked_draft(reply.value.model_dump(), text, currency), reply.provider


def with_defaults(fields: dict[str, Any], audience: Audience | None) -> dict[str, Any]:
    """The fields of a new brief, with buyers, language and size filled in where they are missing."""
    playbook = load_playbook()
    if audience is None and fields["segment"] is None:
        fields = {**fields, "segment": playbook.defaults.segment}
    wanted = fields["segment"] or playbook.defaults.segment
    segment = next(one for one in playbook.segments if one.id == wanted)
    return {
        **fields,
        "language": fields["language"] or (audience.language if audience else segment.languages[0]),
        "size": fields["size"] or segment.sizes[0],
    }


def _prices(product: Product | None) -> tuple[str, bool, bool]:
    """The currency for the text's prices, and whether the product already has a price and an old price."""
    if product is None:
        return Currency.BDT, False, False
    return product.currency, product.price is not None, product.original_price is not None


def _check_choices(brief: Brief) -> None:
    has_offer = brief.offer_text is not None or brief.product.original_price is not None
    problem = brief_problem(brief.goal, brief.segment, brief.occasion, has_offer=has_offer)
    if problem:
        raise ValidationFailedError(problem)


def _owned_audience(uow: UnitOfWork, workspace_id: int, audience_id: int, *, lock: bool = False) -> Audience:
    """Another workspace's audience looks exactly like a missing one (404)."""
    audience = AudienceRepository(uow.session).get(workspace_id, audience_id, lock=lock)
    if audience is None:
        raise NotFoundError("Audience not found")
    return audience


def _editable_audience(uow: UnitOfWork, workspace_id: int, audience_id: int, *, lock: bool = False) -> Audience:
    audience = _owned_audience(uow, workspace_id, audience_id, lock=lock)
    if audience.is_archived:
        raise ConflictError(AUDIENCE_ARCHIVED)
    return audience


def _chosen_audience(uow: UnitOfWork, workspace_id: int, audience_id: int | None) -> Audience | None:
    return None if audience_id is None else _editable_audience(uow, workspace_id, audience_id)


def _owned_brief(uow: UnitOfWork, workspace_id: int, brief_id: int, *, lock: bool = False) -> Brief:
    """Another workspace's brief looks exactly like a missing one (404)."""
    brief = BriefRepository(uow.session).get(workspace_id, brief_id, lock=lock)
    if brief is None:
        raise NotFoundError("Brief not found")
    return brief


def _commit_audience(uow: UnitOfWork, audience: Audience, user_id: int, event: str) -> AudienceRead:
    """Save the audience with the event that says what was done to it."""
    with unique_name(AUDIENCE_NAME_TAKEN):
        uow.session.flush()  # a new audience gets its public id here
        subject = Subject(SubjectType.AUDIENCE, audience.public_id)
        home = audience.workspace_id
        uow.record(DomainEvent(event, user_id, audience.name, workspace_id=home, subject=subject))
        uow.commit()
    uow.session.refresh(audience)
    return AudienceRead.model_validate(audience)


def _commit_brief(uow: UnitOfWork, brief: Brief, user_id: int, event: str) -> BriefRead:
    """Save the brief with the event that says what was done to it."""
    uow.session.flush()  # a new brief gets its public id here
    subject = Subject(SubjectType.BRIEF, brief.public_id)
    uow.record(DomainEvent(event, user_id, brief.product_name, workspace_id=brief.workspace_id, subject=subject))
    uow.commit()
    uow.session.refresh(brief)
    return BriefRead.model_validate(brief)
