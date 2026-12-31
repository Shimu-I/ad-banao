"""AdService: the ad use cases (make a draft, edit, rewrite one text, paint a background, check, approve, download).

Each use case reads what it needs in one short transaction, calls the AI and draws the picture with no transaction
open, then saves in a second transaction. When a change is saved the ad must still have the version that was drawn
from, else the request is refused as a conflict instead of overwriting someone else's edit.

Every saved change adds a version (services/ad_versions.py). It has no approval yet: an approval belongs to one version
(invariant 2). Activity lines are domain events, written only after the change commits.
"""

from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import asdict, dataclass, field, replace
from typing import Any

from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import (
    ConflictError,
    NotFoundError,
    UnavailableError,
    UpstreamError,
    ValidationFailedError,
)
from app.db.conventions import utcnow
from app.db.models import (
    Ad,
    AdApproval,
    AdStatus,
    AdVersion,
    CheckResult,
    File,
    Product,
    Severity,
    VerificationFinding,
    VerificationRun,
)
from app.domain import ai_background, events
from app.domain.ads import (
    TEXT_FIELDS,
    SceneError,
    build_scene,
    cutout_of,
    edited_scene,
    rewritten_scene,
    scene_size,
    scene_text,
    with_cutout,
    with_texts,
)
from app.domain.catalog import AdSize, CopySource, FileKind, Language, Template
from app.domain.check_rules import RULESET_VERSION, rule_for
from app.domain.events import AdEventKind, AdMoment, DomainEvent, Subject, SubjectType
from app.domain.generation import Provider, generate_copy
from app.domain.grounding import facts_from_product, offer_facts
from app.domain.images import ImageRejected, inspect_image
from app.domain.pagination import cut_page
from app.domain.profile_checks import blocked_for, check_product
from app.domain.quotas import QuotaKind
from app.providers import backgrounds
from app.rendering.drawing import check_choices, preview_scene
from app.rendering.render import can_read_photo
from app.rendering.scene import RENDERER_VERSION
from app.repositories import AdRepository, DesignSpecRepository, ProductRepository
from app.schemas.ads import (
    AdAiBackground,
    AdCreate,
    AdDesign,
    AdListQuery,
    AdPage,
    AdPreview,
    AdRead,
    AdRewrite,
    AdUpdate,
    AdVersionPage,
    AdVersionRead,
    CheckRead,
    VerificationRead,
)
from app.schemas.pagination import CursorQuery
from app.services.ad_versions import VersionContent, add_version
from app.services.drawings import Drawing, draw_scene
from app.services.files import StorageService, register
from app.services.paintings import paint
from app.services.quotas import QuotaService
from app.services.text_checks import reject_bad_words
from app.services.uow import UnitOfWork
from app.services.uploads import PICTURE_MISSING, Picture, stored_picture
from app.services.workspaces import scope
from app.storage import Storage
from app.verification.ads import Outcome, overall, verify_ad

NOT_CHECKED = ["Reading the words back out of the finished picture (OCR) is not built yet."]
NO_SCENE = "This ad has no saved design and cannot be edited"
NO_CUTOUT = "The background of this photo was not removed yet."
CHANGED_MEANWHILE = "This ad was changed while it was being drawn. Reload it and try again."


@dataclass(frozen=True)
class _Snapshot:
    """What a change reads from the ad in its first transaction."""

    ad_id: int
    version_id: int
    scene: dict[str, Any]
    product_name: str


@dataclass(frozen=True)
class _Happened:
    """What a use case did to an ad: the audit action with its text, and the event for product analytics."""

    action: str
    detail: str
    kind: AdEventKind
    facts: dict[str, str | int] = field(default_factory=dict)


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
        self._quotas = QuotaService(units, settings)
        self._drawing_turn = drawing_turn if drawing_turn is not None else nullcontext()

    # --- reads ---------------------------------------------------------------------------------------------------

    def list_owned(self, user_id: int, query: AdListQuery) -> AdPage:
        """One page of the workspace's ads, newest first."""
        with self._units() as uow:
            found = AdRepository(uow.session).list_page(
                scope(uow, user_id),
                product_id=query.product_id,
                status=AdStatus(query.status) if query.status else None,
                before=query.cursor,
                limit=query.limit + 1,
            )
            ads, next_cursor = cut_page(found, query.limit, lambda ad: ad.id)
            return AdPage(items=[ad_read(ad) for ad in ads], next_cursor=next_cursor)

    def get(self, user_id: int, ad_id: int) -> AdRead:
        """One of the workspace's ads."""
        with self._units() as uow:
            return ad_read(_owned_ad(uow, scope(uow, user_id), ad_id))

    def content_hash(self, user_id: int, ad_id: int) -> str | None:
        """Which content the ad has now; a finished job names it."""
        with self._units() as uow:
            return _owned_ad(uow, scope(uow, user_id), ad_id).content_hash

    def image(self, user_id: int, ad_id: int) -> Picture:
        """The ad's rendered PNG, tagged with its content hash."""
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            key, etag = ad.rendered_image_path, ad.content_hash or ""
        return stored_picture(self._storage, key, PICTURE_MISSING, etag)

    def background_image(self, user_id: int, ad_id: int) -> Picture:
        """The AI background of the ad."""
        with self._units() as uow:
            key = (_owned_ad(uow, scope(uow, user_id), ad_id).scene or {}).get("background") or ""
        if not ai_background.KEY_PATTERN.match(key):
            raise NotFoundError("This ad has no AI background")
        return stored_picture(self._storage, key[3:], "The AI background is missing")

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
            run = AdRepository(uow.session).latest_run(ad.workspace_id, ad.id)
            if run is None:
                raise NotFoundError("This ad has not been checked yet")
            return verification_read(ad, run)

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
            if command.cutout and not product.has_cutout:
                raise ValidationFailedError(NO_CUTOUT)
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
                cutout=command.cutout,
            )
            product_name = product.name
        texts, source = dict(given), str(CopySource.YOU)
        if len(given) < len(TEXT_FIELDS):
            copy = generate_copy(facts, self._providers, command.language)
            texts = {**copy.fields(), **given}
            source = copy.source
        drawing = self._draw(with_texts(blank, texts, source))
        with self._units() as uow:
            ad = AdRepository(uow.session).add(scope(uow, user_id), Ad(product_id=product_id))
            _save_drawing(uow, ad, user_id, drawing)
            _record(
                uow,
                ad,
                user_id,
                _Happened(events.AD_CREATED, product_name, AdEventKind.CREATED, {"copy_source": source}),
            )
            return _commit_and_read(uow, ad)

    def edit(self, user_id: int, ad_id: int, command: AdUpdate) -> AdRead:
        """Change the words or the choices and draw the ad again. An approved ad goes back to draft."""
        changes = _changes(command)
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            snapshot = _snapshot(ad)
            if not changes:
                return ad_read(ad)
            scene = _edited(snapshot.scene, changes, ad.product)
        if command.post is not None:
            reject_bad_words("post text", command.post.texts, command.post.info)
        _check_choices(scene["size"], scene["template"], scene.get("background"))
        edited = _Happened(events.AD_UPDATED, snapshot.product_name, AdEventKind.EDITED)
        return self._save_edit(user_id, snapshot, self._draw(scene), edited)

    def preview(self, user_id: int, command: AdPreview) -> Picture:
        """A small picture of the ad as edit() would draw it with these changes. Nothing is stored."""
        changes = _changes(command)
        changes.pop("ad_id")
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), command.ad_id)
            scene = _edited(_snapshot(ad).scene, changes, ad.product)
        try:
            with self._drawing_turn:
                return Picture(preview_scene(scene, self._storage), "image/png")
        except SceneError as exc:
            raise ValidationFailedError(str(exc)) from exc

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
        rewritten = _Happened(events.AD_REWRITTEN, detail, AdEventKind.REWRITTEN, {"field": command.field})
        return self._save_edit(user_id, snapshot, self._draw(scene), rewritten)

    def set_ai_background(self, user_id: int, ad_id: int, command: AdAiBackground) -> AdRead:
        """Paint a background with an AI and use it. The photo, the words and the price are not touched."""
        with self._units() as uow:
            snapshot = _snapshot(_owned_ad(uow, scope(uow, user_id), ad_id))
        if not backgrounds.available(self._settings):
            raise UnavailableError("AI backgrounds are not switched on for this site.")
        try:
            prompt = ai_background.build_prompt(command.mood, snapshot.product_name)
        except ai_background.AiBackgroundError as exc:
            raise ValidationFailedError(str(exc)) from exc
        try:
            # Only a failed painting is given back: once there is a picture, the free allowance is used.
            with self._quotas.turn(user_id, QuotaKind.AI_BACKGROUND):
                data = paint(self._units, self._settings, prompt)
                painted = StorageService(self._storage).save(data, inspect_image(data), FileKind.BACKGROUND)
        except (ai_background.AiBackgroundError, ImageRejected) as exc:
            raise UpstreamError(str(exc)) from exc
        drawing = self._draw({**snapshot.scene, "background": ai_background.STORED_PREFIX + painted.storage_key})
        drawing = replace(drawing, background=painted)
        name, kind = snapshot.product_name, AdEventKind.BACKGROUND_PAINTED
        happened = _Happened(events.AD_AI_BACKGROUND, name, kind, {"mood": command.mood})
        return self._save_edit(user_id, snapshot, drawing, happened)

    def verify(self, user_id: int, ad_id: int) -> VerificationRead:
        """Check the ad against the product's details: problems make it "needs_fix", a clean result "verified"."""
        started_at = utcnow()
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            if ad.scene is None:
                raise ConflictError("This ad has no saved design and cannot be checked")
            expected, scene = ad.current_version_id, ad.scene
        photos = [self._storage.get(scene[name]) for name in ("photo_key", "cutout_key") if scene.get(name)]
        stored = bool(photos) and None not in photos
        with self._drawing_turn:  # decoding a photo takes as much memory as drawing it
            readable = stored and all(can_read_photo(photo) for photo in photos if photo is not None)
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id, lock=True)
            if ad.current_version_id != expected or ad.scene is None:
                raise ConflictError(CHANGED_MEANWHILE)
            product = ad.product
            outcomes = verify_ad(
                {**ad.scene, "offer": _offer(uow, ad)},
                product,
                product.brand,
                photo_is_stored=stored,
                photo_is_readable=readable,
            )
            result = overall(outcomes)
            run = VerificationRun(
                ad_version_id=ad.current_version_id,
                ruleset_version=RULESET_VERSION,
                outcome=CheckResult(result),
                started_at=started_at,
                findings=[_finding(outcome) for outcome in outcomes],
            )
            uow.session.add(run)
            if result != "verified":
                _take_back_approval(ad)
            checked = _Happened(
                events.AD_VERIFIED, f"{product.name}: {result}", AdEventKind.CHECKED, {"result": result}
            )
            _record(uow, ad, user_id, checked)
            uow.commit()
            uow.session.refresh(run)
            return verification_read(ad, run)

    def approve(self, user_id: int, ad_id: int) -> AdRead:
        """Approve the current version; only when the latest check covers this version and found nothing."""
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id, lock=True)
            version, run = ad.current_version, AdRepository(uow.session).latest_run(ad.workspace_id, ad.id)
            if version is None or run is None or run.ad_version_id != version.id or run.outcome != CheckResult.VERIFIED:
                raise ConflictError(
                    "Check the ad first. Only an ad whose latest check passed can be approved.", code="not_verified"
                )
            if version.approval is None:
                version.approval = AdApproval(approved_by=user_id)
            _record(uow, ad, user_id, _Happened(events.AD_APPROVED, ad.product.name, AdEventKind.APPROVED))
            return _commit_and_read(uow, ad)

    def history(self, user_id: int, ad_id: int, query: CursorQuery) -> AdVersionPage:
        """One page of the ad's versions, newest first."""
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            found = AdRepository(uow.session).versions(
                ad.workspace_id, ad.id, before=query.cursor, limit=query.limit + 1
            )
            versions, next_cursor = cut_page(found, query.limit, lambda version: version.version_no)
            items = [version_read(version, ad) for version in versions]
            return AdVersionPage(items=items, next_cursor=next_cursor)

    def version_image(self, user_id: int, ad_id: int, version_no: int) -> Picture:
        """The picture of one version, also when the ad shows another one now."""
        with self._units() as uow:
            version = _version(uow, _owned_ad(uow, scope(uow, user_id), ad_id), version_no)
            key, etag = version.render.storage_key if version.render else None, version.content_hash or ""
        return stored_picture(self._storage, key, PICTURE_MISSING, etag)

    def revert(self, user_id: int, ad_id: int, version_no: int) -> AdRead:
        """Go back to an earlier version by copying it, picture included, into a new one. The history stays."""
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id, lock=True)
            old = _version(uow, ad, version_no)
            if old.id == ad.current_version_id:
                raise ConflictError("The ad already shows this version.")
            if old.scene is None:
                raise ConflictError(NO_SCENE)
            content = VersionContent(old.scene, old.content_hash, old.render, old.renderer_version)
            add_version(ad, user_id, content, made_from=old)
            detail = f"{ad.product.name}: version {version_no}"
            reverted = _Happened(events.AD_UPDATED, detail, AdEventKind.REVERTED, {"to_version": version_no})
            _record(uow, ad, user_id, reverted)
            return _commit_and_read(uow, ad)

    def download(self, user_id: int, ad_id: int) -> Picture:
        """The finished picture as a file, only while the current version is approved."""
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), ad_id)
            if not ad.approval_is_valid:
                raise ConflictError(
                    "Approve the ad before downloading it. Any edit needs a new approval.", code="not_approved"
                )
            key = ad.rendered_image_path
            downloaded = _event(ad, user_id, _Happened(events.AD_DOWNLOADED, ad.product.name, AdEventKind.DOWNLOADED))
        png = self._stored_png(key)
        with self._units() as uow:
            uow.record(downloaded)
            uow.commit()
        return Picture(png, "image/png", filename=f"adbanao-ad-{ad_id}.png")

    # --- helpers -------------------------------------------------------------------------------------------------

    def _draw(self, scene: dict[str, Any]) -> Drawing:
        return draw_scene(scene, self._storage, self._drawing_turn)

    def _save_edit(self, user_id: int, snapshot: _Snapshot, drawing: Drawing, happened: _Happened) -> AdRead:
        with self._units() as uow:
            ad = _owned_ad(uow, scope(uow, user_id), snapshot.ad_id, lock=True)
            if ad.current_version_id != snapshot.version_id:
                raise ConflictError(CHANGED_MEANWHILE)
            _save_drawing(uow, ad, user_id, drawing)
            _record(uow, ad, user_id, happened)
            return _commit_and_read(uow, ad)

    def _stored_png(self, key: str | None) -> bytes:
        png = self._storage.get(key) if key else None
        if png is None:
            raise NotFoundError(PICTURE_MISSING)
        return png


def _owned_product(uow: UnitOfWork, workspace_id: int, product_id: int) -> Product:
    product = ProductRepository(uow.session).get(workspace_id, product_id)
    if product is None:
        raise NotFoundError("Product not found")
    return product


def _owned_ad(uow: UnitOfWork, workspace_id: int, ad_id: int, *, lock: bool = False) -> Ad:
    ad = AdRepository(uow.session).get(workspace_id, ad_id, lock=lock)
    if ad is None:
        raise NotFoundError("Ad not found")
    return ad


def _version(uow: UnitOfWork, ad: Ad, version_no: int) -> AdVersion:
    version = AdRepository(uow.session).version(ad.workspace_id, ad.id, version_no)
    if version is None:
        raise NotFoundError("Version not found")
    return version


def _event(ad: Ad, user_id: int, happened: _Happened) -> DomainEvent:
    """The event about the ad and its current version, which must have their numbers already."""
    moment = None
    if ad.current_version_id is not None:
        moment = AdMoment(happened.kind, ad.id, ad.current_version_id, happened.facts)
    subject = Subject(SubjectType.AD, ad.public_id)
    return DomainEvent(
        happened.action, user_id, happened.detail, workspace_id=ad.workspace_id, subject=subject, ad=moment
    )


def _record(uow: UnitOfWork, ad: Ad, user_id: int, happened: _Happened) -> None:
    uow.session.flush()  # gives a new ad and a new version their numbers
    uow.record(_event(ad, user_id, happened))


def _snapshot(ad: Ad) -> _Snapshot:
    version = ad.current_version
    if version is None or version.scene is None:
        raise ConflictError(NO_SCENE)
    return _Snapshot(ad.id, version.id, dict(version.scene), ad.product.name)


def _changes(command: AdUpdate | AdPreview) -> dict[str, Any]:
    """The fields the user sent, checked the same way for saving and for a preview.

    Raises:
        ValidationFailedError: A text or choice an ad cannot be without was emptied, or a text has bad words.
    """
    changes = command.model_dump(exclude_unset=True)
    if "layout" in changes:
        changes["layout"] = command.layout.model_dump(exclude_none=True) if command.layout is not None else None
    for name in (*TEXT_FIELDS, "size", "template", "language", "cutout"):
        if name in changes and changes[name] is None:
            raise ValidationFailedError(f"{name} cannot be empty")
    added = [extra.text for extra in command.layout.extras] if command.layout is not None else []
    reject_bad_words("ad text", *[changes.get(name) for name in TEXT_FIELDS], added)
    return changes


def _edited(scene: dict[str, Any], changes: dict[str, Any], product: Product) -> dict[str, Any]:
    """The scene after an edit, with the cutout of its own photo when the seller wants that.

    Raises:
        ConflictError: The product has another photo by now, so its cutout is not of the photo in this ad.
        ValidationFailedError: There is no cutout.
    """
    wanted = changes.pop("cutout", None)
    edited = edited_scene(scene, changes, logo_key=product.brand.logo_path)
    if wanted is None:
        return edited
    if wanted and scene.get("photo_key") != product.image_path:
        raise ConflictError("The product has a new photo. Create the ad again to use it.")
    if wanted and not product.has_cutout:
        raise ValidationFailedError(NO_CUTOUT)
    return with_cutout(edited, cutout_of(product) if wanted else None)


def _check_choices(size: str, template: str, background: str | None) -> None:
    try:
        check_choices(size, template, background)
    except SceneError as exc:
        raise ValidationFailedError(str(exc)) from exc


def _save_drawing(uow: UnitOfWork, ad: Ad, user_id: int, drawing: Drawing) -> None:
    """Make the drawing the ad's next version, and list its pictures as the workspace's files.

    Without a row in files the clean-up would take a picture for a leftover.
    """
    if drawing.background is not None:
        register(uow, ad.workspace_id, user_id, drawing.background)
    picture: File = register(uow, ad.workspace_id, user_id, drawing.image)
    add_version(ad, user_id, VersionContent(drawing.scene, drawing.content_hash, picture, RENDERER_VERSION))


def _offer(uow: UnitOfWork, ad: Ad) -> str:
    """The offer of the brief the ad was made for, as it is now: the ad may speak of it. Empty for other ads."""
    design_id = ad.current_version.design_spec_id if ad.current_version else None
    brief = DesignSpecRepository(uow.session).brief_of(ad.workspace_id, design_id) if design_id else None
    return offer_facts(brief.offer_text or "", brief.offer_ends_on) if brief else ""


def _take_back_approval(ad: Ad) -> None:
    if ad.current_version is not None:
        ad.current_version.approval = None


def _commit_and_read(uow: UnitOfWork, ad: Ad) -> AdRead:
    uow.commit()
    uow.session.refresh(ad)  # the timestamps the database set
    return ad_read(ad)


def _finding(outcome: Outcome) -> VerificationFinding:
    return VerificationFinding(
        rule_code=rule_for(outcome.module).code,
        result=CheckResult(outcome.result),
        severity=Severity(outcome.severity) if outcome.severity else None,
        message=outcome.message,
        suggestion=outcome.suggestion,
        evidence=outcome.evidence or None,
    )


def ad_read(ad: Ad) -> AdRead:
    """The ad as the API returns it."""
    scene = ad.scene or {}
    return AdRead(
        id=ad.id,
        product_id=ad.product_id,
        product_name=ad.product.name,
        status=ad.status.value,
        headline=scene_text(scene, "headline"),
        tagline=scene_text(scene, "tagline"),
        cta=scene.get("cta"),
        description=scene_text(scene, "description"),
        language=scene_text(scene, "language") or Language.EN,
        size=scene.get("size", AdSize.FB),
        template=scene_text(scene, "template") or Template.FOREST,
        background=scene.get("background"),
        cutout=bool(scene.get("cutout_key")),
        layout=scene.get("layout"),
        design=_design_read(scene.get("design")),
        badge=scene_text(scene, "badge") or None,
        contact=scene_text(scene, "contact") or None,
        post=scene.get("post"),
        copy_source=scene.get("copy_source", CopySource.BASIC),
        image_url=f"/api/v1/ads/{ad.id}/image",
        approved=ad.approval_is_valid,
        created_at=ad.created_at,
        updated_at=ad.updated_at,
    )


def _design_read(stored: object) -> AdDesign | None:
    """The design of a scene; None for older ads, and for a damaged one from a backup, which cannot be drawn either."""
    try:
        return AdDesign.model_validate(stored) if stored else None
    except ValidationError:
        return None


def version_read(version: AdVersion, ad: Ad) -> AdVersionRead:
    """One line of the ad's history as the API returns it."""
    approval = version.approval
    return AdVersionRead(
        version_no=version.version_no,
        headline=scene_text(version.scene, "headline"),
        size=scene_size(version.scene),
        copy_source=version.copy_source,
        current=version.id == ad.current_version_id,
        approved=approval is not None,
        approved_at=approval.approved_at if approval else None,
        created_at=version.created_at,
    )


def verification_read(ad: Ad, run: VerificationRun) -> VerificationRead:
    """A check run as the API returns it."""
    return VerificationRead(
        ad_id=ad.id,
        result=run.outcome.value,
        current=run.ad_version_id == ad.current_version_id,
        checked_at=run.finished_at,
        checks=[
            CheckRead(
                module=finding.rule.module.value,
                result=finding.result.value,
                severity=finding.severity.value if finding.severity else None,
                message=finding.message,
                suggestion=finding.suggestion,
                evidence=finding.evidence,
            )
            for finding in run.findings
        ],
        not_checked=NOT_CHECKED,
    )
