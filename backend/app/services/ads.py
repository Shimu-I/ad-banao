"""AdService: the ad use cases (make a draft, edit, rewrite one text, paint a background, check, approve, download).

Each use case reads what it needs in one short transaction, calls the AI and draws the picture with no transaction
open, then saves in a second transaction. When a change is saved the ad must still be the one that was drawn from
(same content hash), else the request is refused as a conflict instead of overwriting someone else's edit.

Every saved change goes through `_record_edit`, which also takes back an earlier approval: an approval belongs to one
exact content (invariant 2). Activity lines are domain events, written only after the change commits.
"""

from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from typing import Any

from app.core.config import Settings
from app.core.errors import (
    ConflictError,
    NotFoundError,
    QuotaExceededError,
    UnavailableError,
    UpstreamError,
    ValidationFailedError,
)
from app.db.models import (
    Ad,
    AdStatus,
    CheckModule,
    CheckResult,
    Product,
    Severity,
    VerificationCheck,
    VerificationReport,
)
from app.domain import ai_background, events
from app.domain.ads import (
    TEXT_FIELDS,
    SceneError,
    build_scene,
    content_hash,
    edited_scene,
    rewritten_scene,
    with_texts,
)
from app.domain.catalog import AdSize, CopySource, FileKind, Language, Template
from app.domain.events import DomainEvent
from app.domain.generation import Provider, generate_copy
from app.domain.grounding import facts_from_product
from app.domain.images import ImageRejected, inspect_image
from app.domain.pagination import cut_page
from app.domain.profile_checks import blocked_for, check_product
from app.providers import backgrounds
from app.rendering.drawing import check_choices, render_scene
from app.rendering.render import can_read_photo
from app.rendering.scene import SIZES
from app.repositories import AdRepository, ProductRepository
from app.schemas.ads import (
    AdAiBackground,
    AdCreate,
    AdListQuery,
    AdPage,
    AdRead,
    AdRewrite,
    AdUpdate,
    CheckRead,
    VerificationRead,
)
from app.services.files import StorageService, StoredImage, register
from app.services.text_checks import reject_bad_words
from app.services.uow import UnitOfWork
from app.services.uploads import Picture
from app.services.workspaces import scope
from app.storage import Storage
from app.verification.ads import Outcome, overall, verify_ad

NOT_CHECKED = ["Reading the words back out of the finished picture (OCR) is not built yet."]
NO_SCENE = "This ad has no saved design and cannot be edited"
CHANGED_MEANWHILE = "This ad was changed while it was being drawn. Reload it and try again."
BACKGROUND_MEDIA = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


@dataclass(frozen=True)
class Drawing:
    """A scene drawn and stored, ready to be saved on an ad."""

    scene: dict[str, Any]
    image: StoredImage
    content_hash: str
    background: StoredImage | None = None  # painted for this scene


@dataclass(frozen=True)
class _Snapshot:
    """What a change reads from the ad in its first transaction."""

    ad_id: int
    scene: dict[str, Any]
    content_hash: str | None
    product_name: str


class AdService:
    """The ad use cases for one request.

    Args:
        units: Opens a unit of work (one transaction, events published after commit).
        storage: Where photos, backgrounds and rendered ads are kept.
        providers: The text AI providers, in the order they are tried; empty means basic text only.
        settings: The app's settings.
        drawing_turn: Held while an ad is drawn, so requests draw one at a time; None in the job worker, which already
            does one thing at a time.
    """

    def __init__(
        self,
        units: Callable[[], UnitOfWork],
        storage: Storage,
        providers: list[Provider],
        settings: Settings,
        drawing_turn: AbstractContextManager[object] | None = None,
    ) -> None:
        """Keep the request's resources."""
        self._units = units
        self._storage = storage
        self._providers = providers
        self._settings = settings
        self._drawing_turn = drawing_turn if drawing_turn is not None else nullcontext()

    # --- reads ---------------------------------------------------------------------------------------------------

    def list_owned(self, user_id: int, query: AdListQuery) -> AdPage:
        """One page of the workspace's ads, newest first."""
        with self._units() as uow:
            found = AdRepository(uow.session).list_page(
                scope(uow, user_id), product_id=query.product_id, before=query.cursor, limit=query.limit + 1
            )
            ads, next_cursor = cut_page(found, query.limit, lambda ad: ad.id)
            return AdPage(items=[ad_read(ad) for ad in ads], next_cursor=next_cursor)

    def get(self, user_id: int, ad_id: int) -> AdRead:
        """One of the workspace's ads."""
        with self._units() as uow:
            return ad_read(_owned_ad(uow, scope(uow, user_id), ad_id))

    def content_hash(self, user_id: int, ad_id: int) -> str | None:
        """Which content the ad has now; an approval and a finished job name it."""
        with self._units() as uow:
            return _owned_ad(uow, scope(uow, user_id), ad_id).content_hash

    def image(self, user_id: int, ad_id: int) -> Picture:
        """The ad's rendered PNG, tagged with its content hash."""
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            key, etag = ad.rendered_image_path, ad.content_hash or ""
        return Picture(self._stored_png(key), "image/png", etag=etag)

    def background_image(self, user_id: int, ad_id: int) -> Picture:
        """The AI background of the ad."""
        with self._units() as uow:
            key = (_owned_ad(uow, scope(uow, user_id), ad_id).scene or {}).get("background") or ""
        if not ai_background.KEY_PATTERN.match(key):
            raise NotFoundError("This ad has no AI background")
        data = self._storage.get(key[3:])
        if data is None:
            raise NotFoundError("The AI background is missing")
        return Picture(data, BACKGROUND_MEDIA[key.rsplit(".", 1)[1]])

    def background_options(self) -> dict[str, Any]:
        """Whether AI backgrounds are switched on for this site, and the moods to choose from."""
        return {
            "available": backgrounds.available(self._settings),
            "daily_limit": self._settings.ai.background_daily_limit,
            "moods": [{"key": k, "label": v[0]} for k, v in ai_background.MOODS.items()],
        }

    def latest_verification(self, user_id: int, ad_id: int) -> VerificationRead:
        """The latest check of the ad; "current" is False once the ad has been edited since."""
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            if not ad.reports:
                raise NotFoundError("This ad has not been checked yet")
            return verification_read(ad, ad.reports[-1])

    # --- changes -------------------------------------------------------------------------------------------------

    def create_draft(self, user_id: int, product_id: int, command: AdCreate) -> AdRead:
        """Write the ad text from the product's facts (unless the user gave it), draw the ad and save it as a draft."""
        given = {name: getattr(command, name) for name in TEXT_FIELDS if getattr(command, name)}
        with self._units() as uow:
            product = _owned_product(uow, scope(uow, user_id), product_id)
            issues = check_product(product, product.brand)
            if blocked_for(issues, "rendering"):
                raise ValidationFailedError(
                    "The product is not ready for an ad.",
                    details={"issues": [asdict(i) for i in issues if i.blocks in ("generation", "rendering")]},
                )
            _check_choices(command.size, command.template, command.background)
            reject_bad_words("ad text", *given.values())
            facts = facts_from_product(product, product.brand)
            blank = build_scene(
                product,
                product.brand,
                size=command.size,
                template=command.template,
                background=command.background,
                language=command.language,
                texts=dict.fromkeys(TEXT_FIELDS, ""),
                copy_source=CopySource.YOU,
            )
            product_name = product.name
        texts, source = dict(given), str(CopySource.YOU)
        if len(given) < len(TEXT_FIELDS):
            copy = generate_copy(facts, self._providers, command.language)
            texts = {**copy.fields(), **given}
            source = copy.source
        drawing = self._draw(with_texts(blank, texts, source))
        with self._units() as uow:
            ad = Ad(product_id=product_id, status=AdStatus.DRAFT)
            workspace_id = scope(uow, user_id)
            _register_pictures(uow, workspace_id, user_id, drawing)
            _apply(ad, drawing)
            AdRepository(uow.session).add(workspace_id, ad)
            uow.record(DomainEvent(events.AD_CREATED, user_id, product_name))
            return _commit_and_read(uow, ad)

    def edit(self, user_id: int, ad_id: int, command: AdUpdate) -> AdRead:
        """Change the words or the choices and draw the ad again. An approved ad goes back to draft."""
        changes = command.model_dump(exclude_unset=True)
        if "layout" in changes:
            changes["layout"] = command.layout.model_dump(exclude_none=True) if command.layout is not None else None
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            snapshot = _snapshot(ad)
            for name in (*TEXT_FIELDS, "size", "template", "language"):
                if name in changes and changes[name] is None:
                    raise ValidationFailedError(f"{name} cannot be empty")
            if not changes:
                return ad_read(ad)
            scene = edited_scene(snapshot.scene, changes, logo_key=ad.product.brand.logo_path)
        reject_bad_words("ad text", *[changes.get(name) for name in TEXT_FIELDS])
        if command.post is not None:
            reject_bad_words("post text", command.post.texts, command.post.info)
        _check_choices(scene["size"], scene["template"], scene.get("background"))
        return self._save_edit(user_id, snapshot, self._draw(scene), events.AD_UPDATED, snapshot.product_name)

    def rewrite_field(self, user_id: int, ad_id: int, command: AdRewrite) -> AdRead:
        """Ask an AI for new wording of one text and draw the ad again.

        If no AI answers (no key, free limit reached, or its text invented facts) nothing changes and the caller
        is told so: the basic template text is never passed off as a rewrite.
        """
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            snapshot = _snapshot(ad)
            facts = facts_from_product(ad.product, ad.product.brand)
        copy = generate_copy(facts, self._providers, snapshot.scene.get("language", Language.EN))
        if copy.source == CopySource.BASIC:
            raise ConflictError(
                "The AI could not write new text right now (it may not be set up, or its free limit is used). "
                "Your text is unchanged."
            )
        scene = rewritten_scene(snapshot.scene, command.field, copy.fields()[command.field], copy.source)
        detail = f"{snapshot.product_name}: {command.field}"
        return self._save_edit(user_id, snapshot, self._draw(scene), events.AD_REWRITTEN, detail)

    def set_ai_background(self, user_id: int, ad_id: int, command: AdAiBackground) -> AdRead:
        """Paint a background with an AI and use it. The photo, the words and the price are not touched."""
        with self._units() as uow:
            snapshot = _snapshot(_owned_ad(uow, scope(uow, user_id), ad_id))
        if not backgrounds.available(self._settings):
            raise UnavailableError("AI backgrounds are not switched on for this site.")
        try:
            prompt = ai_background.build_prompt(command.mood, snapshot.product_name)
            ai_background.take_turn(user_id, self._settings.ai.background_daily_limit)
        except ai_background.AiBackgroundError as exc:
            error = QuotaExceededError if "today" in str(exc) else ValidationFailedError
            raise error(str(exc)) from exc
        try:
            data = backgrounds.generate(self._settings, prompt)
            painted = StorageService(self._storage).save(data, inspect_image(data), FileKind.BACKGROUND)
        except (ai_background.AiBackgroundError, ImageRejected) as exc:
            ai_background.give_back(user_id)
            raise UpstreamError(str(exc)) from exc
        drawing = self._draw({**snapshot.scene, "background": "ai:" + painted.storage_key})
        drawing = replace(drawing, background=painted)
        return self._save_edit(user_id, snapshot, drawing, events.AD_AI_BACKGROUND, snapshot.product_name)

    def verify(self, user_id: int, ad_id: int) -> VerificationRead:
        """Check the ad against the product's details: problems mark it "needs_fix", a clean result "verified"."""
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            if ad.scene is None:
                raise ConflictError("This ad has no saved design and cannot be checked")
            expected, photo_key = ad.content_hash, ad.scene.get("photo_key")
        photo = self._storage.get(photo_key) if photo_key else None
        with self._drawing_turn:  # decoding a photo takes as much memory as drawing it
            readable = photo is not None and can_read_photo(photo)
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            if ad.content_hash != expected or ad.scene is None:
                raise ConflictError(CHANGED_MEANWHILE)
            product = ad.product
            outcomes = verify_ad(
                ad.scene, product, product.brand, photo_is_stored=photo is not None, photo_is_readable=readable
            )
            report = _report(ad, outcomes)
            uow.session.add(report)
            result = overall(outcomes)
            if ad.status != AdStatus.APPROVED or result != "verified":
                ad.status = {"issue_found": AdStatus.NEEDS_FIX, "verified": AdStatus.VERIFIED}.get(
                    result, AdStatus.DRAFT
                )
            if result != "verified":
                _take_back_approval(ad)
            uow.record(DomainEvent(events.AD_VERIFIED, user_id, f"{product.name}: {result}"))
            uow.commit()
            uow.session.refresh(report)
            return verification_read(ad, report)

    # TODO(P3-07): approval moves to immutable ad versions; this stores it on the ad, bound to its content hash.
    def approve(self, user_id: int, ad_id: int) -> AdRead:
        """Approve the ad as it is now; only when the latest check covers this exact content and found nothing."""
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            report = ad.reports[-1] if ad.reports else None
            if (
                report is None
                or report.content_hash != ad.content_hash
                or report.overall_result != CheckResult.VERIFIED
            ):
                raise ConflictError(
                    "Check the ad first. Only an ad whose latest check passed can be approved.", code="not_verified"
                )
            ad.status = AdStatus.APPROVED
            ad.approved_content_hash = ad.content_hash
            ad.approved_at = datetime.now(UTC)
            uow.record(DomainEvent(events.AD_APPROVED, user_id, ad.product.name))
            return _commit_and_read(uow, ad)

    def download(self, user_id: int, ad_id: int) -> Picture:
        """The finished picture as a file, only while the approval still matches the ad's content."""
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            if not ad.approval_is_valid:
                raise ConflictError(
                    "Approve the ad before downloading it. Any edit needs a new approval.", code="not_approved"
                )
            key, product_name = ad.rendered_image_path, ad.product.name
        png = self._stored_png(key)
        with self._units() as uow:
            uow.record(DomainEvent(events.AD_DOWNLOADED, user_id, product_name))
            uow.commit()
        return Picture(png, "image/png", filename=f"adbanao-ad-{ad_id}.png")

    # --- helpers -------------------------------------------------------------------------------------------------

    def _draw(self, scene: dict[str, Any]) -> Drawing:
        """Render the scene and store the PNG; runs with no transaction open."""
        try:
            with self._drawing_turn:
                png = render_scene(scene, self._storage)
        except SceneError as exc:
            raise ValidationFailedError(str(exc)) from exc
        width, height, _ = SIZES[scene["size"]]
        image = StorageService(self._storage).save_render(png, width, height)
        return Drawing(scene, image, content_hash(scene, png))

    def _save_edit(self, user_id: int, snapshot: _Snapshot, drawing: Drawing, event: str, detail: str) -> AdRead:
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), snapshot.ad_id)
            if ad.content_hash != snapshot.content_hash:
                raise ConflictError(CHANGED_MEANWHILE)
            _register_pictures(uow, ad.workspace_id, user_id, drawing)
            _record_edit(ad, drawing)
            uow.record(DomainEvent(event, user_id, detail))
            return _commit_and_read(uow, ad)

    def _stored_png(self, key: str | None) -> bytes:
        png = self._storage.get(key) if key else None
        if png is None:
            raise NotFoundError("The picture of this ad is missing")
        return png


def _owned_product(uow: UnitOfWork, workspace_id: int, product_id: int) -> Product:
    product = ProductRepository(uow.session).get(workspace_id, product_id)
    if product is None:
        raise NotFoundError("Product not found")
    return product


def _owned_ad(uow: UnitOfWork, workspace_id: int, ad_id: int) -> Ad:
    ad = AdRepository(uow.session).get(workspace_id, ad_id)
    if ad is None:
        raise NotFoundError("Ad not found")
    return ad


def _snapshot(ad: Ad) -> _Snapshot:
    if ad.scene is None:
        raise ConflictError(NO_SCENE)
    return _Snapshot(ad.id, dict(ad.scene), ad.content_hash, ad.product.name)


def _check_choices(size: str, template: str, background: str | None) -> None:
    try:
        check_choices(size, template, background)
    except SceneError as exc:
        raise ValidationFailedError(str(exc)) from exc


def _register_pictures(uow: UnitOfWork, workspace_id: int, user_id: int, drawing: Drawing) -> None:
    """List the drawn pictures as the workspace's files; without a row the clean-up would take them for leftovers."""
    for image in (drawing.image, drawing.background):
        if image is not None:
            register(uow, workspace_id, user_id, image)


def _apply(ad: Ad, drawing: Drawing) -> None:
    """Copy the drawn scene's values onto the ad."""
    scene = drawing.scene
    ad.scene = scene
    ad.headline = scene["headline"]
    ad.caption = scene["tagline"]
    ad.description = scene["description"]
    ad.language = scene["language"]
    ad.template_name = scene["template"]
    ad.rendered_image_path = drawing.image.storage_key
    ad.content_hash = drawing.content_hash


def _take_back_approval(ad: Ad) -> None:
    ad.approved_content_hash = None
    ad.approved_at = None


def _record_edit(ad: Ad, drawing: Drawing) -> None:
    """Save an edit: the new scene and picture, and the ad back to draft, since any edit needs a new check."""
    _apply(ad, drawing)
    ad.status = AdStatus.DRAFT
    _take_back_approval(ad)


def _commit_and_read(uow: UnitOfWork, ad: Ad) -> AdRead:
    uow.commit()
    uow.session.refresh(ad)  # the timestamps the database set
    return ad_read(ad)


def _report(ad: Ad, outcomes: list[Outcome]) -> VerificationReport:
    report = VerificationReport(ad_id=ad.id, content_hash=ad.content_hash)
    report.checks = [
        VerificationCheck(
            module=CheckModule(o.module),
            result=CheckResult(o.result),
            severity=Severity(o.severity) if o.severity else None,
            message=o.message,
            suggestion=o.suggestion,
            evidence=o.evidence or None,
        )
        for o in outcomes
    ]
    return report


def ad_read(ad: Ad) -> AdRead:
    """The ad as the API returns it."""
    scene = ad.scene or {}
    return AdRead(
        id=ad.id,
        product_id=ad.product_id,
        product_name=ad.product.name,
        status=ad.status.value,
        headline=ad.headline,
        tagline=ad.caption,
        cta=scene.get("cta"),
        description=ad.description,
        language=ad.language,
        size=scene.get("size", AdSize.FB),
        template=ad.template_name or scene.get("template", Template.FOREST),
        background=scene.get("background"),
        layout=scene.get("layout"),
        post=scene.get("post"),
        copy_source=scene.get("copy_source", CopySource.BASIC),
        image_url=f"/api/v1/ads/{ad.id}/image",
        approved=ad.approval_is_valid,
        created_at=ad.created_at,
        updated_at=ad.updated_at,
    )


def verification_read(ad: Ad, report: VerificationReport) -> VerificationRead:
    """A check run as the API returns it."""
    return VerificationRead(
        ad_id=ad.id,
        result=report.overall_result.value,
        current=report.content_hash == ad.content_hash,
        checked_at=report.created_at,
        checks=[
            CheckRead(
                module=c.module.value,
                result=c.result.value,
                severity=c.severity.value if c.severity else None,
                message=c.message,
                suggestion=c.suggestion,
                evidence=c.evidence,
            )
            for c in report.checks
        ],
        not_checked=NOT_CHECKED,
    )
