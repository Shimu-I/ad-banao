"""Ads: create a draft from a product, read it, change it, and fetch its picture.

A draft belongs to the user who owns the product's brand. Others get 404, as if it did not exist. Every change
draws the ad again and gives it a new content hash, so an earlier approval stops being valid.
"""

from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.common import UPLOADED_IMAGE, Offset, PathId, QueryId, binary_route, reject_bad_words
from app.api.v1.deps import FileStorage, RequestSettings, Resources, get_current_user, get_verified_user
from app.db import activity
from app.db.models import (
    Ad,
    AdStatus,
    Brand,
    CheckModule,
    CheckResult,
    Product,
    Severity,
    User,
    VerificationCheck,
    VerificationReport,
)
from app.db.session import get_db
from app.domain import ai_background, events
from app.domain.ads import (
    TEXT_FIELDS,
    SceneError,
    build_scene,
    check_choices,
    content_hash,
    render_scene,
    store_png,
)
from app.domain.catalog import AdSize, CopySource, Language, Template
from app.domain.generation import generate_copy
from app.domain.grounding import facts_from_product
from app.domain.images import ImageRejected, inspect_image, save_image
from app.domain.profile_checks import blocked_for, check_product
from app.schemas.ads import AdAiBackground, AdCreate, AdRead, AdRewrite, AdUpdate, CheckRead, VerificationRead
from app.storage import Storage
from app.verification.ads import overall, verify_ad

router = APIRouter(tags=["ads"])


def _get_product(db: Session, user: User, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or product.brand.user_id != user.id:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


def _get_ad(db: Session, user: User, ad_id: int) -> Ad:
    ad = db.get(Ad, ad_id)
    if ad is None or ad.product.brand.user_id != user.id:
        raise HTTPException(status_code=404, detail="Ad not found")
    return ad


def _read(ad: Ad) -> AdRead:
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


def _draw(ad: Ad, scene: dict[str, Any], storage: Storage) -> None:
    """Draw the scene, keep the picture, and copy the scene's values onto the ad. The caller commits."""
    try:
        png = render_scene(scene, storage)
    except SceneError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    ad.scene = scene
    ad.headline = scene["headline"]
    ad.caption = scene["tagline"]
    ad.description = scene["description"]
    ad.language = scene["language"]
    ad.template_name = scene["template"]
    ad.rendered_image_path = store_png(storage, png)
    ad.content_hash = content_hash(scene, png)


@router.post("/products/{product_id}/ads", response_model=AdRead, status_code=201)
def create_ad(
    product_id: PathId,
    resources: Resources,
    payload: AdCreate | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_verified_user),
) -> AdRead:
    """Write the ad text from the product's facts (unless the user gave it), draw the ad and save it as a draft."""
    payload = payload or AdCreate()
    product = _get_product(db, user, product_id)
    issues = check_product(product, product.brand)
    if blocked_for(issues, "rendering"):
        raise HTTPException(
            status_code=422,
            detail={
                "message": "The product is not ready for an ad.",
                "issues": [asdict(i) for i in issues if i.blocks in ("generation", "rendering")],
            },
        )
    try:
        check_choices(payload.size, payload.template, payload.background)
    except SceneError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    given = {name: getattr(payload, name) for name in TEXT_FIELDS if getattr(payload, name)}
    reject_bad_words("ad text", *given.values())
    texts = dict(given)
    source: str = CopySource.YOU
    if len(given) < len(TEXT_FIELDS):
        copy = generate_copy(facts_from_product(product, product.brand), resources.providers, payload.language)
        for name, value in copy.fields().items():
            texts.setdefault(name, value)
        source = copy.source

    scene = build_scene(
        product,
        product.brand,
        size=payload.size,
        template=payload.template,
        background=payload.background,
        language=payload.language,
        texts=texts,
        copy_source=source,
    )
    ad = Ad(product_id=product.id, status=AdStatus.DRAFT)
    _draw(ad, scene, resources.storage)
    db.add(ad)
    activity.record(db, events.AD_CREATED, user.id, detail=product.name)
    db.commit()
    db.refresh(ad)
    return _read(ad)


@router.get("/ads", response_model=list[AdRead])
def list_ads(
    product_id: QueryId = None,
    limit: int = Query(50, ge=1, le=200),
    offset: Offset = 0,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AdRead]:
    """The signed-in user's ads, newest first."""
    stmt = (
        select(Ad)
        .join(Product, Ad.product_id == Product.id)
        .join(Brand, Product.brand_id == Brand.id)
        .where(Brand.user_id == user.id)
        .order_by(Ad.id.desc())
        .limit(limit)
        .offset(offset)
    )
    if product_id is not None:
        stmt = stmt.where(Ad.product_id == product_id)
    return [_read(ad) for ad in db.scalars(stmt)]


@router.get("/ads/{ad_id}", response_model=AdRead)
def get_ad(ad_id: PathId, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> AdRead:
    """Return one of the signed-in user's ads."""
    return _read(_get_ad(db, user, ad_id))


@router.get("/ads/{ad_id}/image", **binary_route("image/png", description="The rendered ad."))
def get_ad_image(
    ad_id: PathId, storage: FileStorage, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Response:
    """Return the ad's rendered PNG."""
    ad = _get_ad(db, user, ad_id)
    png = storage.get(ad.rendered_image_path) if ad.rendered_image_path else None
    if png is None:
        raise HTTPException(status_code=404, detail="The picture of this ad is missing")
    return Response(
        content=png,
        media_type="image/png",
        headers={"Cache-Control": "private, no-cache", "ETag": f'"{ad.content_hash}"'},
    )


@router.patch("/ads/{ad_id}", response_model=AdRead)
def update_ad(
    ad_id: PathId,
    payload: AdUpdate,
    storage: FileStorage,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AdRead:
    """Change the words or the choices and draw the ad again. An approved ad goes back to draft."""
    ad = _get_ad(db, user, ad_id)
    if ad.scene is None:
        raise HTTPException(status_code=409, detail="This ad has no saved design and cannot be edited")
    changes = payload.model_dump(exclude_unset=True)
    for name in TEXT_FIELDS:
        if name in changes and changes[name] is None:
            raise HTTPException(status_code=422, detail=f"{name} cannot be empty")
    for name in ("size", "template", "language"):
        if name in changes and changes[name] is None:
            raise HTTPException(status_code=422, detail=f"{name} cannot be empty")
    if not changes:
        return _read(ad)
    reject_bad_words("ad text", *[changes.get(name) for name in TEXT_FIELDS])
    if payload.post is not None:
        reject_bad_words("post text", payload.post.texts, payload.post.info)

    layout_given = "layout" in changes
    layout = payload.layout.model_dump(exclude_none=True) if payload.layout is not None else None
    changes.pop("layout", None)
    scene = {**ad.scene, **changes}
    scene["logo_key"] = ad.product.brand.logo_path  # a logo added since the ad was made shows up on the next draw
    if layout_given:
        scene.pop("layout", None)
        if layout is not None:
            scene["layout"] = layout
    elif "size" in changes and changes["size"] != ad.scene.get("size"):
        scene.pop("layout", None)  # positions are percentages of one size; another size starts from its own default
    if any(name in changes and changes[name] != ad.scene.get(name) for name in TEXT_FIELDS):
        scene["copy_source"] = (
            CopySource.YOU
        )  # the user changed the words, so they are no longer purely AI or basic text
    try:
        check_choices(scene["size"], scene["template"], scene.get("background"))
    except SceneError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    _draw(ad, scene, storage)
    ad.status = AdStatus.DRAFT  # any edit cancels an approval and asks for a new check
    ad.approved_content_hash = None
    ad.approved_at = None
    activity.record(db, events.AD_UPDATED, user.id, detail=ad.product.name)
    db.commit()
    db.refresh(ad)
    return _read(ad)


@router.get("/ai/backgrounds", response_model=None)  # a plain dict, as before; no response model
def ai_background_options(settings: RequestSettings, user: User = Depends(get_current_user)) -> dict[str, Any]:
    """Whether AI backgrounds are switched on for this site, and the moods to choose from."""
    return {
        "available": ai_background.available(),
        "daily_limit": settings.ai.background_daily_limit,
        "moods": [{"key": k, "label": v[0]} for k, v in ai_background.MOODS.items()],
    }


@router.post("/ads/{ad_id}/ai-background", response_model=AdRead)
def make_ai_background(
    ad_id: PathId,
    payload: AdAiBackground,
    storage: FileStorage,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AdRead:
    """Paint a creative background for this ad with an AI and use it. The photo, words and price are not touched."""
    ad = _get_ad(db, user, ad_id)
    if ad.scene is None:
        raise HTTPException(status_code=409, detail="This ad has no saved design and cannot be edited")
    if not ai_background.available():
        raise HTTPException(status_code=503, detail="AI backgrounds are not switched on for this site.")
    try:
        prompt = ai_background.build_prompt(payload.mood, ad.product.name)
        ai_background.take_turn(user.id)
    except ai_background.AiBackgroundError as exc:
        raise HTTPException(status_code=429 if "today" in str(exc) else 422, detail=str(exc)) from exc
    try:
        data = ai_background.generate(prompt)
        info = inspect_image(data)
        key = save_image(data, info, storage, "backgrounds")
    except (ai_background.AiBackgroundError, ImageRejected) as exc:
        ai_background.give_back(user.id)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    scene = {**ad.scene, "background": "ai:" + key}
    _draw(ad, scene, storage)
    ad.status = AdStatus.DRAFT
    ad.approved_content_hash = None
    ad.approved_at = None
    activity.record(db, events.AD_AI_BACKGROUND, user.id, detail=ad.product.name)
    db.commit()
    db.refresh(ad)
    return _read(ad)


@router.get("/ads/{ad_id}/background", **binary_route(*UPLOADED_IMAGE, description="The AI background."))
def ad_background_image(
    ad_id: PathId,
    storage: FileStorage,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    """The AI background of this ad (only for its owner)."""
    ad = _get_ad(db, user, ad_id)
    key = (ad.scene or {}).get("background") or ""
    if not ai_background.KEY_PATTERN.match(key):
        raise HTTPException(status_code=404, detail="This ad has no AI background")
    data = storage.get(key[3:])
    if data is None:
        raise HTTPException(status_code=404, detail="The AI background is missing")
    media = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}[key.rsplit(".", 1)[1]]
    return Response(content=data, media_type=media, headers={"Cache-Control": "private, max-age=3600"})


@router.post("/ads/{ad_id}/rewrite", response_model=AdRead)
def rewrite_ad_text(
    ad_id: PathId,
    payload: AdRewrite,
    resources: Resources,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AdRead:
    """Ask an AI for new wording of one text and draw the ad again.

    If no AI answers (no key, free limit reached, or its text invented facts) nothing changes and we say so:
    the basic template text is never passed off as a rewrite. The ad goes back to draft like any other edit.
    """
    ad = _get_ad(db, user, ad_id)
    if ad.scene is None:
        raise HTTPException(status_code=409, detail="This ad has no saved design and cannot be edited")
    copy = generate_copy(
        facts_from_product(ad.product, ad.product.brand),
        resources.providers,
        ad.scene.get("language", Language.EN),
    )
    if copy.source == CopySource.BASIC:
        raise HTTPException(
            status_code=409,
            detail=(
                "The AI could not write new text right now (it may not be set up, or its free limit is used). "
                "Your text is unchanged."
            ),
        )
    before = ad.scene.get("copy_source", CopySource.BASIC)
    scene = {**ad.scene, payload.field: copy.fields()[payload.field]}
    # the label stays "AI" only if the whole ad was already written by this AI; otherwise it is a mix
    scene["copy_source"] = copy.source if before == copy.source else CopySource.MIXED
    _draw(ad, scene, resources.storage)
    ad.status = AdStatus.DRAFT
    ad.approved_content_hash = None
    ad.approved_at = None
    activity.record(db, events.AD_REWRITTEN, user.id, detail=f"{ad.product.name}: {payload.field}")
    db.commit()
    db.refresh(ad)
    return _read(ad)


NOT_CHECKED = ["Reading the words back out of the finished picture (OCR) is not built yet."]


def _report_read(ad: Ad, report: VerificationReport) -> VerificationRead:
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


@router.post("/ads/{ad_id}/verify", response_model=VerificationRead)
def verify_ad_route(
    ad_id: PathId, storage: FileStorage, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> VerificationRead:
    """Check the ad against the product's details. Problems mark it "needs_fix"; a clean result marks it "verified"."""
    ad = _get_ad(db, user, ad_id)
    if ad.scene is None:
        raise HTTPException(status_code=409, detail="This ad has no saved design and cannot be checked")
    product = ad.product
    key = ad.scene.get("photo_key")
    outcomes = verify_ad(ad.scene, product, product.brand, photo_is_stored=bool(key and storage.get(key)))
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
    db.add(report)
    result = overall(outcomes)
    if ad.status != AdStatus.APPROVED or result != "verified":
        ad.status = {"issue_found": AdStatus.NEEDS_FIX, "verified": AdStatus.VERIFIED}.get(result, AdStatus.DRAFT)
    if result != "verified":
        ad.approved_content_hash = None
        ad.approved_at = None
    activity.record(db, events.AD_VERIFIED, user.id, detail=f"{product.name}: {result}")
    db.commit()
    db.refresh(report)
    return _report_read(ad, report)


@router.get("/ads/{ad_id}/verification", response_model=VerificationRead)
def get_verification(
    ad_id: PathId, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> VerificationRead:
    """The latest check of this ad. "current" is False once the ad has been edited since."""
    ad = _get_ad(db, user, ad_id)
    if not ad.reports:
        raise HTTPException(status_code=404, detail="This ad has not been checked yet")
    return _report_read(ad, ad.reports[-1])


# TODO(P3-07): approval moves to immutable ad versions; this stores it on the ad, bound to its content hash.
@router.post("/ads/{ad_id}/approve", response_model=AdRead)
def approve_ad(ad_id: PathId, db: Session = Depends(get_db), user: User = Depends(get_verified_user)) -> AdRead:
    """Approve the ad as it is now. Allowed only when the latest check covers this exact content and found nothing."""
    ad = _get_ad(db, user, ad_id)
    report = ad.reports[-1] if ad.reports else None
    if report is None or report.content_hash != ad.content_hash or report.overall_result != CheckResult.VERIFIED:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "not_verified",
                "message": "Check the ad first. Only an ad whose latest check passed can be approved.",
            },
        )
    ad.status = AdStatus.APPROVED
    ad.approved_content_hash = ad.content_hash
    ad.approved_at = datetime.now(UTC)
    activity.record(db, events.AD_APPROVED, user.id, detail=ad.product.name)
    db.commit()
    db.refresh(ad)
    return _read(ad)


@router.get("/ads/{ad_id}/download", **binary_route("image/png", description="The approved ad as a file."))
def download_ad(
    ad_id: PathId, storage: FileStorage, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Response:
    """The finished picture as a file, only while the approval still matches the ad's content."""
    ad = _get_ad(db, user, ad_id)
    if not ad.approval_is_valid:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "not_approved",
                "message": "Approve the ad before downloading it. Any edit needs a new approval.",
            },
        )
    png = storage.get(ad.rendered_image_path) if ad.rendered_image_path else None
    if png is None:
        raise HTTPException(status_code=404, detail="The picture of this ad is missing")
    activity.record(db, events.AD_DOWNLOADED, user.id, detail=ad.product.name)
    db.commit()
    return Response(
        content=png,
        media_type="image/png",
        headers={
            "Content-Disposition": f'attachment; filename="adbanao-ad-{ad.id}.png"',
            "Cache-Control": "private, no-store",
        },
    )
