"""PlannerService: plans the ads for a brief and keeps the plan (P5-10, ADR 0049).

Built like BriefService: what the AI needs is read first, the AI is asked with no transaction open, then the plan is
stored. VariantService draws the ads of the plan.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.ai.planner.inputs import BrandVoice, Buyers, PlanInput
from app.ai.planner.plan import make_plan
from app.ai.planner.spec import DesignSpec
from app.ai.router import AiRouter
from app.db.models import Audience, Brand, Brief, DesignSpecRecord
from app.domain.grounding import facts_from_product
from app.repositories import AudienceRepository, DesignSpecRepository, UserRepository
from app.services.briefs import check_ready, check_wishes, open_brief
from app.services.uow import UnitOfWork
from app.services.workspaces import scope


@dataclass(frozen=True)
class StoredDesign:
    """A design and where it came from.

    Attributes:
        id: Its number.
        brief_id: The brief it is for.
        source: The AI provider, or "basic" for the rules.
        spec: The design.
        created_at: When it was made.
    """

    id: int
    brief_id: int
    source: str
    spec: DesignSpec
    created_at: datetime


class PlannerService:
    """Plans for one request.

    Args:
        units: Opens a unit of work (one transaction, events published after commit).
        ai_router: Asks the AI; when no provider gives a usable plan, the rules make one.
    """

    def __init__(self, units: Callable[[], UnitOfWork], ai_router: AiRouter) -> None:
        """Keep the request's resources."""
        self._units = units
        self._ai_router = ai_router

    def plan(self, user_id: int, brief_id: int) -> StoredDesign:
        """Plan three variants for a brief and store them. An earlier plan of the brief stays.

        Raises:
            NotFoundError: The workspace has no such brief.
            ConflictError: The brief is archived, also when that happened while the AI was asked.
            ValidationFailedError: The product or the brief no longer has what an ad needs.
        """
        with self._units() as uow:
            workspace_id = scope(uow, user_id)
            brief = open_brief(uow, workspace_id, brief_id)
            check_ready(brief.product)
            check_wishes(brief)
            wanted = plan_input(uow, workspace_id, user_id, brief)
        spec, source = make_plan(self._ai_router, wanted)
        with self._units() as uow:
            brief = open_brief(uow, scope(uow, user_id), brief_id)
            row = design_row(brief.id, user_id, source, spec)
            DesignSpecRepository(uow.session).add(brief.workspace_id, row)
            uow.commit()
            return StoredDesign(row.id, row.brief_id, row.source, spec, row.created_at)


def design_row(brief_id: int, user_id: int, source: str, spec: DesignSpec) -> DesignSpecRecord:
    """The row for a design; its workspace is set when it is added."""
    return DesignSpecRecord(
        brief_id=brief_id,
        playbook_version=spec.playbook_version,
        source=source,
        spec=spec.model_dump(mode="json"),
        created_by=user_id,
    )


def plan_input(uow: UnitOfWork, workspace_id: int, user_id: int, brief: Brief) -> PlanInput:
    """Everything the planner needs, as plain values."""
    audience = AudienceRepository(uow.session).get(workspace_id, brief.audience_id) if brief.audience_id else None
    user, brand = UserRepository(uow.session).get(user_id), brief.product.brand
    return PlanInput(
        facts=facts_from_product(brief.product, brand),
        goal=brief.goal,
        buyers=_buyers(audience) if audience else Buyers(segment=brief.segment),
        occasion=brief.occasion,
        offer_text=brief.offer_text or "",
        offer_ends_on=brief.offer_ends_on,
        notes=brief.notes or "",
        language=brief.language,
        size=brief.size,
        brand=brand_voice(brand),
        reader_language=user.language if user else brief.language,
    )


def _buyers(audience: Audience) -> Buyers:
    return Buyers(
        age_min=audience.age_min,
        age_max=audience.age_max,
        gender_focus=audience.gender_focus,
        location=audience.location_type,
        spending=audience.spending,
        interests=tuple(audience.interests),
        reading_level=audience.reading_level,
    )


def brand_voice(brand: Brand) -> BrandVoice:
    """How the brand looks and speaks, as plain values."""
    return BrandVoice(
        swatches=tuple(colour.lower() for colour in (*brand.primary_colors, *brand.secondary_colors)),
        type_pair=brand.type_pair,
        traits=tuple(brand.traits),
        vision=brand.vision or "",
        style=brand.style_text or "",
        words_always=tuple(brand.words_always),
        words_never=tuple(brand.words_never),
    )
