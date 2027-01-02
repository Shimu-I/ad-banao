"""VariantService: three ads for a brief, of which the person picks one (P5-15, ADR 0054).

One job plans them, finds a background for each and draws them. They are suggestions and no ads yet: a pick copies one,
as it was drawn, into version 1 of a new ad. A day later the others are thrown away with everything they showed.
"""

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from app.ai.planner.scene import variant_scene
from app.ai.planner.spec import DesignSpec, Rationale
from app.ai.router import AiRouter
from app.core.config import Settings
from app.core.errors import NotFoundError, ValidationFailedError
from app.db.models import Ad, AdVariant, Brand, DesignSpecRecord
from app.domain import events
from app.domain.ads import SceneError, contact_line
from app.domain.catalog import BackgroundSource
from app.domain.events import AdEventKind, AdMoment, DomainEvent, Subject, SubjectType
from app.domain.jobs import JobKind, SystemJobKind
from app.domain.quotas import QuotaKind
from app.jobs.queue import ClaimedJob
from app.jobs.worker import Handler, Sessions
from app.rendering.scene import RENDERER_VERSION
from app.repositories import AdRepository, DesignSpecRepository, OldVariantRepository, UnusedFileRepository
from app.schemas.ads import AdRead
from app.schemas.jobs import JobResult
from app.schemas.variants import DesignRead, ReasonsRead, StrategyRead, VariantRead
from app.services.activity_log import activity_log
from app.services.ad_versions import VersionContent, add_version
from app.services.ads import ad_read
from app.services.backgrounds import Backdrop, BackgroundService
from app.services.briefs import open_brief, owned_brief
from app.services.drawings import Drawing, draw_scene
from app.services.files import register
from app.services.planner import PlannerService, StoredDesign
from app.services.quotas import QuotaService
from app.services.uow import UnitOfWork, request_units
from app.services.uploads import PICTURE_MISSING, Picture, stored_picture
from app.services.workspaces import scope
from app.storage import Storage

KEPT_FOR = timedelta(days=1)
"""How long suggestions can be seen and picked."""

DELETED_AFTER = KEPT_FOR + timedelta(hours=1)
"""When they are deleted: a little later, so a pick in the last second does not meet the clean-up."""

GONE = "These suggestions are gone. They are kept for a day; ask for new ones."

logger = logging.getLogger(__name__)


class VariantService:
    """The suggestions for one request or job.

    Args:
        units: Opens a unit of work (one transaction, events published after commit).
        storage: Where photos, backgrounds and pictures are kept.
        ai_router: Plans the ads; without an AI the rules do.
        settings: The app's settings.
        drawing_turn: Held while an ad is drawn, so requests draw one at a time; None in the job worker.
    """

    def __init__(
        self,
        units: Callable[[], UnitOfWork],
        storage: Storage,
        ai_router: AiRouter,
        settings: Settings,
        drawing_turn: AbstractContextManager[object] | None = None,
    ) -> None:
        """Keep the request's resources."""
        self._units = units
        self._storage = storage
        self._planner = PlannerService(units, ai_router)
        self._backgrounds = BackgroundService(units, storage, ai_router, settings)
        self._quotas = QuotaService(units, settings)
        self._drawing_turn = drawing_turn if drawing_turn is not None else nullcontext()

    def generate(self, user_id: int, brief_id: int) -> DesignRead:
        """Plan and draw three ads for a brief. Earlier suggestions can still be picked, but are no longer shown.

        Raises:
            NotFoundError: The workspace has no such brief.
            ConflictError: The brief is archived.
            ValidationFailedError: The product or the brief lacks something an ad needs.
            QuotaExceededError: The person had as many sets as a day allows.
        """
        with self._quotas.turn(user_id, QuotaKind.AD_VARIANTS):
            design = self._planner.plan(user_id, brief_id)
            scenes = self._scenes(user_id, design)
            backdrops = self._backgrounds.choose(user_id, design.spec)
            drawings = [
                draw_scene({**scene, "background": found.key}, self._storage, self._drawing_turn, found.image)
                for scene, found in zip(scenes, backdrops, strict=True)
            ]
            return self._save(user_id, design, drawings, backdrops)

    def latest(self, user_id: int, brief_id: int) -> DesignRead | None:
        """The newest suggestions for a brief; None when there are none from the last day."""
        with self._units() as uow:
            workspace_id = scope(uow, user_id)
            brief = owned_brief(uow, workspace_id, brief_id)
            found = DesignSpecRepository(uow.session).latest_drawn(workspace_id, brief.id, _since())
            return design_read(found) if found else None

    def image(self, user_id: int, design_id: int, number: int) -> Picture:
        """The picture of one suggestion."""
        with self._units() as uow:
            variant = _variant(uow, scope(uow, user_id), design_id, number)
            key, etag = variant.picture.storage_key, variant.content_hash
        return stored_picture(self._storage, key, PICTURE_MISSING, etag)

    def pick(self, user_id: int, design_id: int, number: int) -> AdRead:
        """Make an ad from one suggestion: its version 1 is the scene and the picture the person saw.

        Picking the same one again gives the same ad, so a double click makes no second one.
        """
        with self._units() as uow:
            workspace_id = scope(uow, user_id)
            variant = _variant(uow, workspace_id, design_id, number, lock=True)
            ads = AdRepository(uow.session)
            if variant.ad_id is not None and (earlier := ads.get(workspace_id, variant.ad_id)):
                return ad_read(earlier)
            product = variant.design.brief.product
            ad = ads.add(workspace_id, Ad(product_id=product.id))
            content = VersionContent(variant.scene, variant.content_hash, variant.picture, variant.renderer_version)
            add_version(ad, user_id, content, design_id=design_id)
            uow.session.flush()  # gives the ad and its version their numbers
            variant.ad_id = ad.id
            uow.record(_picked(ad, variant, user_id, product.name))
            uow.commit()
            uow.session.refresh(ad)  # the timestamps the database set
            return ad_read(ad)

    # --- helpers -------------------------------------------------------------------------------------------------

    def _scenes(self, user_id: int, design: StoredDesign) -> list[dict[str, Any]]:
        """The three scenes, still without their backgrounds."""
        with self._units() as uow:
            product = open_brief(uow, scope(uow, user_id), design.brief_id).product
            post = {"texts": {}, "info": _post_details(product.brand)}
            try:
                return [
                    variant_scene(design.spec, number, product, product.brand, copy_source=design.source)
                    | {"post": post}
                    for number in range(len(design.spec.variants))
                ]
            except SceneError as exc:
                raise ValidationFailedError(str(exc)) from exc

    def _save(
        self, user_id: int, design: StoredDesign, drawings: list[Drawing], backdrops: tuple[Backdrop, ...]
    ) -> DesignRead:
        with self._units() as uow:
            workspace_id = scope(uow, user_id)
            brief = open_brief(uow, workspace_id, design.brief_id)
            designs = DesignSpecRepository(uow.session)
            earlier = designs.latest_drawn(workspace_id, brief.id, _since())
            for number, (drawing, backdrop) in enumerate(zip(drawings, backdrops, strict=True), start=1):
                stored = drawing.background
                variant = AdVariant(
                    workspace_id=workspace_id,
                    design_spec_id=design.id,
                    number=number,
                    scene=drawing.scene,
                    content_hash=drawing.content_hash,
                    renderer_version=RENDERER_VERSION,
                    background_source=backdrop.source,
                    picture=register(uow, workspace_id, user_id, drawing.image),
                    background=register(uow, workspace_id, user_id, stored) if stored else None,
                )
                uow.session.add(variant)
            again = None
            if earlier is not None:
                facts = {"design_id": design.id, "instead_of": earlier.id}
                again = AdMoment(AdEventKind.REGENERATED, facts=facts, brief_id=brief.id)
            uow.record(
                DomainEvent(
                    events.VARIANTS_GENERATED,
                    user_id,
                    brief.product.name,
                    workspace_id=workspace_id,
                    subject=Subject(SubjectType.BRIEF, brief.public_id),
                    ad=again,
                )
            )
            uow.commit()
        made = self.latest(user_id, design.brief_id)
        if made is None:
            raise NotFoundError(GONE)
        return made


def _since() -> datetime:
    return datetime.now(UTC) - KEPT_FOR


def _variant(uow: UnitOfWork, workspace_id: int, design_id: int, number: int, *, lock: bool = False) -> AdVariant:
    found = DesignSpecRepository(uow.session).variant(workspace_id, design_id, number, _since(), lock=lock)
    if found is None:
        raise NotFoundError(GONE)
    return found


def _post_details(brand: Brand) -> dict[str, str]:
    """What the brand's profile says about delivery and ordering, for the text to post with the ad."""
    order = contact_line(brand) if brand.whatsapp else ""
    return {name: text for name, text in (("delivery", brand.delivery_area), ("order", order)) if text}


def _picked(ad: Ad, variant: AdVariant, user_id: int, product_name: str) -> DomainEvent:
    facts: dict[str, str | int] = {
        "variant": variant.number,
        "design_id": variant.design_spec_id,
        "archetype": variant.scene["design"]["archetype"],
        "copy_source": variant.design.source,
        "background": variant.background_source,
    }
    moment = AdMoment(AdEventKind.PICKED, ad.id, ad.current_version_id, facts, brief_id=variant.design.brief_id)
    subject = Subject(SubjectType.AD, ad.public_id)
    return DomainEvent(
        events.AD_CREATED, user_id, product_name, workspace_id=ad.workspace_id, subject=subject, ad=moment
    )


def design_read(design: DesignSpecRecord) -> DesignRead:
    """The suggestions as the API returns them."""
    spec = DesignSpec.model_validate(design.spec)
    planned = spec.variants
    return DesignRead(
        id=design.id,
        brief_id=design.brief_id,
        source=design.source,
        strategy=StrategyRead(angle=spec.strategy.angle, message=spec.strategy.message),
        variants=[
            _variant_read(one, planned[one.number - 1].rationale, planned[one.number - 1].background.source)
            for one in design.variants
        ],
        created_at=design.created_at,
        expires_at=design.created_at + KEPT_FOR,
    )


def _variant_read(variant: AdVariant, reasons: Rationale, planned: BackgroundSource) -> VariantRead:
    scene = variant.scene
    return VariantRead(
        number=variant.number,
        headline=scene["headline"],
        tagline=scene["tagline"],
        cta=scene["cta"],
        badge=scene["badge"] or None,
        description=scene["description"],
        reasons=ReasonsRead(
            layout=reasons.layout,
            palette=reasons.palette,
            fonts=reasons.fonts,
            # The plan gave its reason before anyone looked for a picture; it may speak of one that was not found.
            background=reasons.background if variant.background_source == planned else None,
        ),
        background_source=BackgroundSource(variant.background_source),
        image_url=f"/api/v1/designs/{variant.design_spec_id}/variants/{variant.number}/image",
        ad_id=variant.ad_id,
    )


def with_variants(
    sessions: Sessions, service: Callable[[Callable[[], UnitOfWork]], VariantService], otherwise: Handler
) -> Handler:
    """A job handler that makes suggestions, in a session of their own, and gives every other job to otherwise.

    Args:
        sessions: Opens a session for one job.
        service: Builds the service that works in the job's units of work.
        otherwise: Handles the other kinds.
    """

    def handle(job: ClaimedJob) -> dict[str, Any]:
        if job.kind != JobKind.AD_VARIANTS:
            return otherwise(job)
        if job.user_id is None:
            raise ValueError(f"nobody asked for this {job.kind} job")
        with sessions() as session:
            units = request_units(session, activity_log(session), job.payload["workspace_id"])
            design = service(units).generate(job.user_id, job.payload["brief_id"])
            return JobResult(design_id=design.id).model_dump()

    return handle


@dataclass(frozen=True)
class DiscardReport:
    """What one run threw away."""

    designs: int
    variants: int


class VariantDiscard:
    """The daily job that throws away old suggestions, and the designs that no ad was made from."""

    def __init__(self, units: Callable[[], UnitOfWork]) -> None:
        """Keep the source of units of work."""
        self._units = units

    def run(self) -> DiscardReport:
        """Delete them and mark the pictures that nothing else shows; the clean-up of the files does the rest."""
        now = datetime.now(UTC)
        with self._units() as uow:
            found = OldVariantRepository(uow.session).discard(now - DELETED_AFTER)
            files = UnusedFileRepository(uow.session)
            for file in found.files:
                files.mark_if_unused(file, now)
            uow.commit()
            report = DiscardReport(found.designs, found.variants)
        logger.info("old suggestions: designs=%d variants=%d", report.designs, report.variants)
        return report


def with_variant_discard(discard: VariantDiscard, otherwise: Handler) -> Handler:
    """A job handler that throws away old suggestions for its own kind and gives every other job to otherwise."""

    def handle(job: ClaimedJob) -> dict[str, Any]:
        if job.kind == SystemJobKind.VARIANTS_DISCARD:
            return asdict(discard.run())
        return otherwise(job)

    return handle
