"""AdService: the ad use cases (make a draft, edit, rewrite one text, paint a background, check, approve, download).

Each use case reads what it needs in one short transaction, calls the AI and draws the picture with no transaction
open, then saves in a second transaction. When a change is saved the ad must still have the version that was drawn
from, else the request is refused as a conflict instead of overwriting someone else's edit.

Every saved change adds a version (services/ad_versions.py). It has no approval yet: an approval belongs to one version
(invariant 2). Activity lines are domain events, written only after the change commits.
"""

import hashlib
import re
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import PurePosixPath
from types import SimpleNamespace
from typing import Any, cast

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
    Brand,
    Brief,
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
from app.domain.check_rules import RULESET_VERSION
from app.domain.events import AdEventKind, AdMoment, DomainEvent, Subject, SubjectType
from app.domain.generation import Provider, generate_copy
from app.domain.grounding import facts_from_product, offer_facts
from app.domain.images import ImageRejected, inspect_image
from app.domain.opinion import Opinion
from app.domain.pagination import cut_page
from app.domain.profile_checks import blocked_for, check_product, issue_fields
from app.domain.quotas import QuotaKind
from app.domain.read_back import languages_of, words_of
from app.domain.readability import MeasuredAd
from app.domain.records import BrandRecord, ProductRecord
from app.domain.sentences import say
from app.providers import backgrounds
from app.providers.vision import photo_checkers
from app.rendering.drawing import check_choices, measure_scene, preview_scene
from app.rendering.render import can_read_photo
from app.rendering.scene import RENDERER_VERSION
from app.repositories import AdRepository, CheckRuleRepository, DesignSpecRepository, ProductRepository
from app.schemas.ads import (
    AdAiBackground,
    AdCreate,
    AdDesign,
    AdFix,
    AdFixRead,
    AdListQuery,
    AdPage,
    AdPreview,
    AdRead,
    AdRewrite,
    AdUpdate,
    AdVersionPage,
    AdVersionRead,
    AdWordsRead,
    CheckRead,
    FixedCheckRead,
    PictureReading,
    VerificationRead,
    WordsPlace,
)
from app.schemas.pagination import CursorQuery
from app.schemas.words import MessageWords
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
from app.verification.ads import Outcome, overall
from app.verification.repair import Judge, repair
from app.verification.rules import REGISTRY, FixableRule, RuleContext, run_rules
from app.verification.rules.base import NewWords
from app.verification.rules.opinion import AiOpinion
from app.verification.rules.read_back import WordsReadBack

ON_REQUEST = frozenset({WordsReadBack.code, AiOpinion.code})
"""The rules that look at the picture only when the seller asks for it."""

NOT_READ_BACK = say("ad.words_not_read_back")
NO_SCENE = say("ad.no_design_to_edit")
NO_CUTOUT = say("ad.no_cutout")
CHANGED_MEANWHILE = say("ad.changed_while_drawn")


@dataclass(frozen=True)
class _Snapshot:
    """What a change reads from the ad in its first transaction."""

    ad_id: int
    version_id: int
    scene: dict[str, Any]
    product_name: str


@dataclass(frozen=True)
class _Finished:
    """The saved picture of a version, and the version of the renderer that drew it."""

    key: str | None
    renderer_version: int | None


@dataclass(frozen=True)
class _Happened:
    """What a use case did to an ad: the audit action with its text, and the event for product analytics."""

    action: str
    detail: str
    kind: AdEventKind
    facts: dict[str, str | int] = field(default_factory=dict)


@dataclass(frozen=True)
class _Seen:
    """What the checks need of the drawn ad and its pictures."""

    photo_is_stored: bool = False
    photo_is_readable: bool = False
    picture: MeasuredAd | None = None
    logo_is_stored: bool = False
    logo_is_intact: bool = False

    def put_into(self, context: RuleContext) -> RuleContext:
        """The context with this in it."""
        return replace(
            context,
            photo_is_stored=self.photo_is_stored,
            photo_is_readable=self.photo_is_readable,
            picture=self.picture,
            could_draw=self.picture is not None,
            logo_is_stored=self.logo_is_stored,
            logo_is_intact=self.logo_is_intact,
        )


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
            return ad_read(owned_ad(uow, scope(uow, user_id), ad_id))

    def content_hash(self, user_id: int, ad_id: int) -> str | None:
        """Which content the ad has now; a finished job names it."""
        with self._units() as uow:
            return owned_ad(uow, scope(uow, user_id), ad_id).content_hash

    def image(self, user_id: int, ad_id: int) -> Picture:
        """The ad's rendered PNG, tagged with its content hash."""
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id)
            key, etag = ad.rendered_image_path, ad.content_hash or ""
        return stored_picture(self._storage, key, PICTURE_MISSING, etag)

    def background_image(self, user_id: int, ad_id: int) -> Picture:
        """The AI background of the ad."""
        with self._units() as uow:
            key = (owned_ad(uow, scope(uow, user_id), ad_id).scene or {}).get("background") or ""
        if not ai_background.KEY_PATTERN.match(key):
            raise NotFoundError(say("ad.no_ai_background"))
        return stored_picture(self._storage, key[3:], say("ad.ai_background_missing"))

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
            ad = owned_ad(uow, scope(uow, user_id), ad_id)
            run = AdRepository(uow.session).latest_run(ad.workspace_id, ad.id)
            if run is None:
                raise NotFoundError(say("ad.not_checked_yet"))
            return self._report(ad, run)

    # --- changes -------------------------------------------------------------------------------------------------

    def create_draft(self, user_id: int, product_id: int, command: AdCreate) -> AdRead:
        """Write the ad text from the product's facts (unless the user gave it), draw the ad and save it as a draft."""
        given = {name: getattr(command, name) for name in TEXT_FIELDS if getattr(command, name)}
        with self._units() as uow:
            product = _owned_product(uow, scope(uow, user_id), product_id)
            issues = check_product(product, product.brand)
            if blocked_for(issues, "rendering"):
                raise ValidationFailedError(
                    say("ad.product_not_ready"),
                    details={"issues": [issue_fields(i) for i in issues if i.blocks in ("generation", "rendering")]},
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
            ad = owned_ad(uow, scope(uow, user_id), ad_id)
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
            ad = owned_ad(uow, scope(uow, user_id), command.ad_id)
            scene = _edited(_snapshot(ad).scene, changes, ad.product)
        try:
            with self._drawing_turn:
                return Picture(preview_scene(scene, self._storage), "image/png")
        except SceneError as exc:
            raise ValidationFailedError(exc.message) from exc

    def rewrite_field(self, user_id: int, ad_id: int, command: AdRewrite) -> AdRead:
        """Ask an AI for new wording of one text and draw the ad again.

        If no AI answers (no key, free limit reached, or its text invented facts) nothing changes and the caller
        is told so: the basic template text is never passed off as a rewrite.
        """
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id)
            snapshot = _snapshot(ad)
            facts = facts_from_product(ad.product, ad.product.brand)
        copy = generate_copy(facts, self._providers, snapshot.scene.get("language", Language.EN))
        if copy.source == CopySource.BASIC:
            raise ConflictError(say("ad.ai_cannot_write"))
        scene = rewritten_scene(snapshot.scene, command.field, copy.fields()[command.field], copy.source)
        detail = f"{snapshot.product_name}: {command.field}"
        rewritten = _Happened(events.AD_REWRITTEN, detail, AdEventKind.REWRITTEN, {"field": command.field})
        return self._save_edit(user_id, snapshot, self._draw(scene), rewritten)

    def set_ai_background(self, user_id: int, ad_id: int, command: AdAiBackground) -> AdRead:
        """Paint a background with an AI and use it. The photo, the words and the price are not touched."""
        with self._units() as uow:
            snapshot = _snapshot(owned_ad(uow, scope(uow, user_id), ad_id))
        if not backgrounds.available(self._settings):
            raise UnavailableError(say("ad.ai_backgrounds_off"))
        try:
            prompt = ai_background.build_prompt(command.mood)
        except ai_background.AiBackgroundError as exc:
            raise ValidationFailedError(exc.message) from exc
        try:
            # Only a failed painting is given back: once there is a picture, the free allowance is used.
            with self._quotas.turn(user_id, QuotaKind.AI_BACKGROUND):
                data = paint(self._units, self._settings, prompt)
                painted = StorageService(self._storage).save(data, inspect_image(data), FileKind.BACKGROUND)
        except (ai_background.AiBackgroundError, ImageRejected) as exc:
            raise UpstreamError(exc.message) from exc
        drawing = self._draw({**snapshot.scene, "background": ai_background.STORED_PREFIX + painted.storage_key})
        drawing = replace(drawing, background=painted)
        name, kind = snapshot.product_name, AdEventKind.BACKGROUND_PAINTED
        happened = _Happened(events.AD_AI_BACKGROUND, name, kind, {"mood": command.mood})
        return self._save_edit(user_id, snapshot, drawing, happened)

    def verify(self, user_id: int, ad_id: int) -> VerificationRead:
        """Check the ad against the product's details: problems make it "needs_fix", a clean result "verified"."""
        started_at = utcnow()
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id)
            if ad.scene is None:
                raise ConflictError(say("ad.no_design_to_check"))
            expected, scene, finished = ad.current_version_id, ad.scene, _finished(ad)
        seen = self._seen(scene, finished)
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id, lock=True)
            if ad.current_version_id != expected or ad.scene is None:
                raise ConflictError(CHANGED_MEANWHILE)
            run = _check(uow, ad, user_id, seen, started_at)
            uow.commit()
            uow.session.refresh(run)
            return self._report(ad, run)

    def fix(self, user_id: int, ad_id: int, command: AdFix) -> AdFixRead:
        """Repair what the checks find. A repaired ad is a new version with its check; it is never approved here.

        The problems that are gone are marked in the check of the version that had them. When nothing can be repaired
        the ad stays as it is and is only checked.
        """
        started_at = utcnow()
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id)
            snapshot, definitions = _snapshot(ad), CheckRuleRepository(uow.session).definitions()
            finished = _finished(ad)
            context = rule_context(uow, ad, started_at)
            product = cast(ProductRecord, _plain_copy(ad.product))
            context = replace(context, product=product, brand=cast(BrandRecord, _plain_copy(ad.product.brand)))
        facts = facts_from_product(context.product, context.brand)

        def draw(scene: dict[str, Any], saved: _Finished | None = None) -> RuleContext:
            seen = self._seen(scene, saved)
            return seen.put_into(replace(context, scene={**scene, "offer": context.scene["offer"]}))

        def look(scene: dict[str, Any]) -> RuleContext:
            return draw(scene, finished if scene == snapshot.scene else None)

        def write() -> NewWords:
            copy = generate_copy(facts, self._providers, snapshot.scene.get("language", Language.EN))
            return NewWords(copy.fields(), copy.source)

        judge = Judge(look, definitions, draw=draw)
        done = repair(snapshot.scene, judge, only=command.rules, write=write)
        if not done.changed:
            checked = self.verify(user_id, ad_id)
            return AdFixRead(ad=self.get(user_id, ad_id), verification=checked, fixed=[])
        drawing = self._draw(done.scene)
        seen = self._seen(done.scene, _Finished(drawing.image.storage_key, RENDERER_VERSION))
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id, lock=True)
            if ad.current_version_id != snapshot.version_id:
                raise ConflictError(CHANGED_MEANWHILE)
            before = _add_run(uow, snapshot.version_id, list(done.before), started_at)
            uow.session.flush()  # the older version's check comes first
            _save_drawing(uow, ad, user_id, drawing)
            facts_of_it: dict[str, str | int] = {"fixed": len(done.fixed)}
            _record(uow, ad, user_id, _Happened(events.AD_UPDATED, ad.product.name, AdEventKind.EDITED, facts_of_it))
            run = _check(uow, ad, user_id, seen, started_at)
            uow.commit()
            for row in (ad, run, before):
                uow.session.refresh(row)
            fixed = [
                FixedCheckRead(**check_read(one).model_dump(), fixed_by=one.fixed_by)
                for one in before.findings
                if one.fixed_by
            ]
            return AdFixRead(ad=ad_read(ad), verification=self._report(ad, run), fixed=fixed)

    def words(self, user_id: int, ad_id: int) -> AdWordsRead:
        """Where the picture of the current version has words, for a browser that reads them back."""
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id)
            snapshot, version_no = _snapshot(ad), ad.current_version.version_no if ad.current_version else 0
        picture = self._measured_in_turn(snapshot.scene)
        places = []
        for one in picture.texts:
            box, text = one.reading, words_of(snapshot.scene, one.piece)
            places.append(
                WordsPlace(
                    piece=one.piece,
                    languages=languages_of(text),
                    left=box.left,
                    top=box.top,
                    width=box.right - box.left,
                    height=box.bottom - box.top,
                )
            )
        return AdWordsRead(version_no=version_no, words=places)

    def read_back(self, user_id: int, ad_id: int, version_no: int, command: PictureReading) -> VerificationRead:
        """Judge what a browser read in the picture, and add that to the latest check of this version.

        It is advice: the outcome of the check and an approval stay as they are, whatever a browser sends.
        """
        started_at = utcnow()
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id)
            checked_run(uow, ad, version_no)
            scene = _snapshot(ad).scene
        picture, read = self._measured_in_turn(scene), {one.piece: one.text for one in command.words}
        if unknown := read.keys() - {one.piece for one in picture.texts}:
            raise ValidationFailedError(say("ad.unknown_words", names=", ".join(sorted(unknown))))
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id, lock=True)
            run = checked_run(uow, ad, version_no)
            context = replace(rule_context(uow, ad, started_at), picture=picture, read=read)
            outcomes = run_rules(context, CheckRuleRepository(uow.session).definitions())
            run.findings = [
                *(one for one in run.findings if one.rule_code != WordsReadBack.code),
                *(finding_row(one) for one in outcomes if one.rule == WordsReadBack.code),
            ]
            uow.commit()
            uow.session.refresh(run)
            return self._report(ad, run)

    def _report(self, ad: Ad, run: VerificationRun) -> VerificationRead:
        """The check for the API, which also says whether an AI can be asked about this version."""
        asked = any(one.rule_code == AiOpinion.code for one in run.findings)
        can_ask = not asked and run.ad_version_id == ad.current_version_id and bool(photo_checkers(self._settings))
        return verification_read(ad, run, can_ask_ai=can_ask)

    def _measured_in_turn(self, scene: dict[str, Any]) -> MeasuredAd:
        with self._drawing_turn:
            picture = self._measured(scene)
        if picture is None:
            raise ConflictError(say("ad.not_drawn"))
        return picture

    def _seen(self, scene: dict[str, Any], finished: _Finished | None) -> _Seen:
        """Draw the ad for the checks, and look at its pictures in storage; without `finished` at the new drawing."""
        photos = [self._storage.get(scene[name]) for name in ("photo_key", "cutout_key") if scene.get(name)]
        stored = bool(photos) and None not in photos
        logo = self._storage.get(scene["logo_key"]) if scene.get("logo_key") else None
        png = None
        if finished:  # a picture that is gone counts like a damaged one
            png = (self._storage.get(finished.key) if finished.key else None) or b""
        with self._drawing_turn:  # decoding a photo takes as much memory as drawing it
            picture = self._measured(scene, png)
            if finished and picture and picture.look:
                outdated = finished.renderer_version != RENDERER_VERSION
                picture = replace(picture, look=replace(picture.look, is_outdated=outdated))
            return _Seen(
                photo_is_stored=stored,
                photo_is_readable=stored and all(can_read_photo(photo) for photo in photos if photo is not None),
                picture=picture,
                logo_is_stored=logo is not None,
                logo_is_intact=logo is not None and _is_named_after(logo, scene["logo_key"]) and can_read_photo(logo),
            )

    def _measured(self, scene: dict[str, Any], saved: bytes | None = None) -> MeasuredAd | None:
        """How the words of the ad can be read and how its product looks; None when it cannot be drawn any more."""
        try:
            return measure_scene(scene, self._storage, saved)
        except SceneError:
            return None

    def approve(self, user_id: int, ad_id: int) -> AdRead:
        """Approve the current version; only when the latest check covers this version and found nothing."""
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id, lock=True)
            version, run = ad.current_version, AdRepository(uow.session).latest_run(ad.workspace_id, ad.id)
            if version is None or run is None or run.ad_version_id != version.id or run.outcome != CheckResult.VERIFIED:
                current = run if run is not None and version is not None and run.ad_version_id == version.id else None
                raise ConflictError(
                    say("ad.check_before_approval"),
                    code="not_verified",
                    details={"rules": _blocking_rules(current)},
                )
            if version.approval is None:
                version.approval = AdApproval(approved_by=user_id)
            _record(uow, ad, user_id, _Happened(events.AD_APPROVED, ad.product.name, AdEventKind.APPROVED))
            return _commit_and_read(uow, ad)

    def history(self, user_id: int, ad_id: int, query: CursorQuery) -> AdVersionPage:
        """One page of the ad's versions, newest first."""
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id)
            found = AdRepository(uow.session).versions(
                ad.workspace_id, ad.id, before=query.cursor, limit=query.limit + 1
            )
            versions, next_cursor = cut_page(found, query.limit, lambda version: version.version_no)
            items = [version_read(version, ad) for version in versions]
            return AdVersionPage(items=items, next_cursor=next_cursor)

    def version_image(self, user_id: int, ad_id: int, version_no: int, *, direct: bool = False) -> Picture:
        """The picture of one version, also when the ad shows another one now; with direct its bytes, never a link."""
        with self._units() as uow:
            version = _version(uow, owned_ad(uow, scope(uow, user_id), ad_id), version_no)
            key, etag = version.render.storage_key if version.render else None, version.content_hash or ""
        return stored_picture(self._storage, key, PICTURE_MISSING, etag, direct=direct)

    def revert(self, user_id: int, ad_id: int, version_no: int) -> AdRead:
        """Go back to an earlier version by copying it, picture included, into a new one. The history stays."""
        with self._units() as uow:
            ad = owned_ad(uow, scope(uow, user_id), ad_id, lock=True)
            old = _version(uow, ad, version_no)
            if old.id == ad.current_version_id:
                raise ConflictError(say("ad.version_already_shown"))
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
            ad = owned_ad(uow, scope(uow, user_id), ad_id)
            if not ad.approval_is_valid:
                raise ConflictError(say("ad.approve_before_download"), code="not_approved")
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
            ad = owned_ad(uow, scope(uow, user_id), snapshot.ad_id, lock=True)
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
        raise NotFoundError(say("missing.product"))
    return product


def owned_ad(uow: UnitOfWork, workspace_id: int, ad_id: int, *, lock: bool = False) -> Ad:
    """The ad, if the workspace has it; with lock nobody else can change it until the transaction ends."""
    ad = AdRepository(uow.session).get(workspace_id, ad_id, lock=lock)
    if ad is None:
        raise NotFoundError(say("missing.ad"))
    return ad


def _version(uow: UnitOfWork, ad: Ad, version_no: int) -> AdVersion:
    version = AdRepository(uow.session).version(ad.workspace_id, ad.id, version_no)
    if version is None:
        raise NotFoundError(say("missing.version"))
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


def _finished(ad: Ad) -> _Finished:
    version = ad.current_version
    return _Finished(ad.rendered_image_path, version.renderer_version if version else None)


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
            raise ValidationFailedError(say("ad.field_empty", field=name))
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
        raise ConflictError(say("ad.new_photo"))
    if wanted and not product.has_cutout:
        raise ValidationFailedError(NO_CUTOUT)
    return with_cutout(edited, cutout_of(product) if wanted else None)


def _check_choices(size: str, template: str, background: str | None) -> None:
    try:
        check_choices(size, template, background)
    except SceneError as exc:
        raise ValidationFailedError(exc.message) from exc


def _save_drawing(uow: UnitOfWork, ad: Ad, user_id: int, drawing: Drawing) -> None:
    """Make the drawing the ad's next version, and list its pictures as the workspace's files.

    Without a row in files the clean-up would take a picture for a leftover.
    """
    if drawing.background is not None:
        register(uow, ad.workspace_id, user_id, drawing.background)
    picture: File = register(uow, ad.workspace_id, user_id, drawing.image)
    add_version(ad, user_id, VersionContent(drawing.scene, drawing.content_hash, picture, RENDERER_VERSION))


def brief_of(uow: UnitOfWork, ad: Ad) -> Brief | None:
    """The brief the ad was made for, as it is now: the ad may speak of its offer. None for other ads."""
    design_id = ad.current_version.design_spec_id if ad.current_version else None
    return DesignSpecRepository(uow.session).brief_of(ad.workspace_id, design_id) if design_id else None


def rule_context(uow: UnitOfWork, ad: Ad, now: datetime, *, opinion: Opinion | None = None) -> RuleContext:
    """What the rules look at, with the product, the brand and the brief as they are now, but nothing of the picture."""
    brief = brief_of(uow, ad)
    offer = offer_facts(brief.offer_text or "", brief.offer_ends_on) if brief else ""
    return RuleContext(
        {**(ad.scene or {}), "offer": offer},
        ad.product,
        ad.product.brand,
        photo_is_stored=False,
        offer_ends_on=brief.offer_ends_on if brief else None,
        today=now.date(),  # in UTC, which is never ahead of the day in Bangladesh
        opinion=opinion,
    )


def _check(uow: UnitOfWork, ad: Ad, user_id: int, seen: _Seen, started_at: datetime) -> VerificationRun:
    """Judge the current version and keep the result. A problem takes its approval back."""
    if ad.current_version_id is None:
        raise ConflictError(NO_SCENE)
    definitions = CheckRuleRepository(uow.session).definitions()
    outcomes = run_rules(seen.put_into(rule_context(uow, ad, started_at)), definitions)
    seen_before = _seen_before(AdRepository(uow.session).latest_run(ad.workspace_id, ad.id), ad.current_version_id)
    run = _add_run(uow, ad.current_version_id, outcomes, started_at)
    run.findings.extend(seen_before)
    if run.outcome != CheckResult.VERIFIED:
        _take_back_approval(ad)
    detail, facts = f"{ad.product.name}: {run.outcome.value}", {"result": run.outcome.value}
    _record(uow, ad, user_id, _Happened(events.AD_VERIFIED, detail, AdEventKind.CHECKED, dict(facts)))
    return run


def _seen_before(run: VerificationRun | None, version_id: int) -> list[VerificationFinding]:
    """A copy of what was said about this version's picture when asked for: the picture of a version never changes."""
    if run is None or run.ad_version_id != version_id or run.ruleset_version != RULESET_VERSION:
        return []
    copied = ("rule_code", "result", "severity", "message", "suggestion", "evidence", "message_code", "message_values")
    return [
        VerificationFinding(**{name: getattr(one, name) for name in copied})
        for one in run.findings
        if one.rule_code in ON_REQUEST
    ]


def checked_run(uow: UnitOfWork, ad: Ad, version_no: int) -> VerificationRun:
    """The latest check of the version the ad shows, which must be this one."""
    run = AdRepository(uow.session).latest_run(ad.workspace_id, ad.id)
    if ad.current_version is None or ad.current_version.version_no != version_no:
        raise ConflictError(say("ad.read_new_picture"))
    if run is None or run.ad_version_id != ad.current_version_id:
        raise ConflictError(say("ad.check_first"))
    return run


def _add_run(uow: UnitOfWork, version_id: int, outcomes: list[Outcome], started_at: datetime) -> VerificationRun:
    run = VerificationRun(
        ad_version_id=version_id,
        ruleset_version=RULESET_VERSION,
        outcome=CheckResult(overall(outcomes)),
        started_at=started_at,
        findings=[finding_row(outcome) for outcome in outcomes],
    )
    uow.session.add(run)
    return run


_COPIED = (
    *("id", "name", "description", "price", "original_price", "currency", "unit", "specs", "key_features"),
    *("allowed_claims", "image_path", "cutout_path", "is_archived", "logo_path", "tone_notes", "whatsapp"),
    *("page_name", "delivery_area"),
)


def _plain_copy(record: Product | Brand) -> SimpleNamespace:
    """What the rules read of a product or brand, for use after the transaction."""
    return SimpleNamespace(**{name: getattr(record, name) for name in _COPIED if hasattr(record, name)})


_FINGERPRINT = re.compile(r"[0-9a-f]{64}")


def _is_named_after(data: bytes, key: str) -> bool:
    """Whether these are the bytes the key was made from. Older keys are not fingerprints, and say nothing."""
    name = PurePosixPath(key).stem
    return not _FINGERPRINT.fullmatch(name) or hashlib.sha256(data).hexdigest() == name


def _blocking_rules(run: VerificationRun | None) -> list[str]:
    """The codes of the rules that keep an ad from being approved; empty when this version was not checked."""
    findings = run.findings if run else []
    return sorted({one.rule_code for one in findings if one.rule.blocking and one.result != CheckResult.VERIFIED})


def _take_back_approval(ad: Ad) -> None:
    if ad.current_version is not None:
        ad.current_version.approval = None


def _commit_and_read(uow: UnitOfWork, ad: Ad) -> AdRead:
    uow.commit()
    uow.session.refresh(ad)  # the timestamps the database set
    return ad_read(ad)


def finding_row(outcome: Outcome) -> VerificationFinding:
    """The row for one result."""
    return VerificationFinding(
        rule_code=outcome.rule,
        result=CheckResult(outcome.result),
        severity=Severity(outcome.severity) if outcome.severity else None,
        message=outcome.message,
        suggestion=outcome.suggestion,
        evidence=outcome.evidence or None,
        message_code=outcome.code or None,
        message_values=outcome.values or None,
        fixed_by=outcome.fixed_by or None,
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


_FIXABLE = frozenset(rule.code for rule in REGISTRY if isinstance(rule, FixableRule))


def check_read(finding: VerificationFinding) -> CheckRead:
    """One result as the API returns it."""
    return CheckRead(
        module=finding.rule.module.value,
        result=finding.result.value,
        severity=finding.severity.value if finding.severity else None,
        message=finding.message,
        suggestion=finding.suggestion,
        evidence=finding.evidence,
        rule=finding.rule_code,
        blocking=finding.rule.blocking,
        fixable=finding.result == CheckResult.ISSUE_FOUND and finding.rule_code in _FIXABLE,
        code=finding.message_code,
        values=finding.message_values,
    )


def verification_read(ad: Ad, run: VerificationRun, *, can_ask_ai: bool = False) -> VerificationRead:
    """A check run as the API returns it; can_ask_ai says whether the page may offer an AI's opinion."""
    not_checked: list[str] = [] if any(one.rule_code == WordsReadBack.code for one in run.findings) else [NOT_READ_BACK]
    return VerificationRead(
        ad_id=ad.id,
        result=run.outcome.value,
        current=run.ad_version_id == ad.current_version_id,
        checked_at=run.finished_at,
        checks=[check_read(finding) for finding in run.findings],
        not_checked=not_checked,
        can_ask_ai=can_ask_ai,
        not_checked_words=[words for one in not_checked if (words := MessageWords.of(one))],
    )
