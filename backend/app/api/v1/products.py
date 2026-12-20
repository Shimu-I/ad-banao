"""Product routes: create, list, read, change, archive, restore, photo upload, readiness and generated copy."""

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.common import (
    NOT_CHECKED_MESSAGE,
    UPLOADED_IMAGE,
    Offset,
    PathId,
    QueryId,
    binary_route,
    image_error,
    read_upload,
    reject_bad_words,
    screen_photo,
)
from app.api.v1.deps import get_current_user, get_verified_user
from app.core.config import get_settings
from app.db import activity
from app.db.models import Brand, Product, User
from app.db.session import get_db
from app.domain import events
from app.domain.generation import generate_copy
from app.domain.grounding import facts_from_product
from app.domain.images import CONTENT_TYPES, MIN_SIDE_PRODUCT, ImageRejected, inspect_image, save_image
from app.domain.normalize import price_pair_problem
from app.domain.profile_checks import blocked_for, check_product
from app.providers.llm import providers_from_settings
from app.schemas.profiles import (
    GenerateCopyRequest,
    GeneratedCopyRead,
    GroundingIssueRead,
    ImageWarningRead,
    ProductCreate,
    ProductImageResult,
    ProductRead,
    ProductUpdate,
    Readiness,
    ReadinessIssue,
)
from app.storage import get_storage

router = APIRouter(prefix="/products", tags=["products"])


def _get_product(db: Session, user: User, product_id: int) -> Product:
    """A product belongs to the user who owns its brand. Others get 404, as if it did not exist."""
    product = db.get(Product, product_id)
    if product is None or product.brand.user_id != user.id:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


def _ensure_editable(product: Product) -> None:
    if product.is_archived:
        raise HTTPException(status_code=409, detail="Product is archived; restore it first")


def _check_words(fields: dict[str, Any]) -> None:
    reject_bad_words(
        "product details",
        fields.get("name"),
        fields.get("description"),
        fields.get("unit"),
        fields.get("key_features") or [],
        fields.get("allowed_claims") or [],
        [str(v) for v in (fields.get("specs") or {}).values()],
        list((fields.get("specs") or {}).keys()),
    )


def _ensure_name_free(db: Session, brand_id: int, name: str, exclude_id: int | None = None) -> None:
    stmt = select(Product.id).where(
        Product.brand_id == brand_id,
        func.lower(Product.name) == name.lower(),
        Product.is_archived.is_(False),
    )
    if exclude_id is not None:
        stmt = stmt.where(Product.id != exclude_id)
    if db.scalar(stmt.limit(1)) is not None:
        raise HTTPException(status_code=409, detail="This brand already has a product with this name")


@router.post("", response_model=ProductRead, status_code=201)
def create_product(
    payload: ProductCreate, db: Session = Depends(get_db), user: User = Depends(get_verified_user)
) -> Product:
    """Create a product under one of the signed-in user's brands."""
    brand = db.get(Brand, payload.brand_id)
    if brand is None or brand.user_id != user.id:
        raise HTTPException(status_code=404, detail="Brand not found")
    if brand.is_archived:
        raise HTTPException(status_code=409, detail="Brand is archived; restore it first")
    _ensure_name_free(db, brand.id, payload.name)
    _check_words(payload.model_dump())
    product = Product(**payload.model_dump())
    db.add(product)
    activity.record(db, events.PRODUCT_CREATED, user.id, detail=payload.name)
    db.commit()
    db.refresh(product)
    return product


@router.get("", response_model=list[ProductRead])
def list_products(
    brand_id: QueryId = None,
    include_archived: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: Offset = 0,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[Product]:
    """List the signed-in user's products, optionally for one brand or including archived ones."""
    stmt = (
        select(Product)
        .join(Brand, Product.brand_id == Brand.id)
        .where(Brand.user_id == user.id)
        .order_by(Product.id)
        .limit(limit)
        .offset(offset)
    )
    if brand_id is not None:
        stmt = stmt.where(Product.brand_id == brand_id)
    if not include_archived:
        stmt = stmt.where(Product.is_archived.is_(False))
    return list(db.scalars(stmt))


@router.get("/{product_id}", response_model=ProductRead)
def get_product(product_id: PathId, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Product:
    """Return one of the signed-in user's products."""
    return _get_product(db, user, product_id)


@router.patch("/{product_id}", response_model=ProductRead)
def update_product(
    product_id: PathId,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Product:
    """Change a product's facts; prices and units are normalised."""
    product = _get_product(db, user, product_id)
    _ensure_editable(product)
    changes = payload.model_dump(exclude_unset=True)
    _check_words(changes)
    if "name" in changes and changes["name"].lower() != product.name.lower():
        _ensure_name_free(db, product.brand_id, changes["name"], exclude_id=product.id)
    problem = price_pair_problem(
        changes.get("price", product.price), changes.get("original_price", product.original_price)
    )
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    for field, value in changes.items():
        setattr(product, field, value)
    activity.record(db, events.PRODUCT_UPDATED, user.id, detail=product.name)
    db.commit()
    db.refresh(product)
    return product


@router.post("/{product_id}/archive", response_model=ProductRead)
def archive_product(
    product_id: PathId, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Product:
    """Archive a product: hidden from lists, kept for the ads that use it."""
    # Archived rather than deleted: existing ads keep pointing at it.
    product = _get_product(db, user, product_id)
    product.is_archived = True
    activity.record(db, events.PRODUCT_ARCHIVED, user.id, detail=product.name)
    db.commit()
    db.refresh(product)
    return product


@router.post("/{product_id}/restore", response_model=ProductRead)
def restore_product(
    product_id: PathId, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Product:
    """Bring an archived product back."""
    product = _get_product(db, user, product_id)
    if product.is_archived:
        if product.brand.is_archived:
            raise HTTPException(status_code=409, detail="Brand is archived; restore it first")
        _ensure_name_free(db, product.brand_id, product.name, exclude_id=product.id)
    product.is_archived = False
    activity.record(db, events.PRODUCT_RESTORED, user.id, detail=product.name)
    db.commit()
    db.refresh(product)
    return product


@router.post("/{product_id}/image", response_model=ProductImageResult)
def upload_product_image(
    product_id: PathId,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProductImageResult:
    """Upload the original product photo after checking it; the bytes are stored unchanged."""
    product = _get_product(db, user, product_id)
    _ensure_editable(product)
    data = read_upload(file)
    try:
        info = inspect_image(data, min_side=MIN_SIDE_PRODUCT)
    except ImageRejected as exc:
        raise image_error(exc) from exc

    warnings = [ImageWarningRead(code=w.code, message=w.message) for w in info.warnings]
    duplicate = db.scalar(
        select(Product)
        .where(
            Product.brand_id == product.brand_id,
            Product.image_sha256 == info.sha256,
            Product.id != product.id,
            Product.is_archived.is_(False),
        )
        .limit(1)
    )
    if duplicate is not None:
        warnings.append(
            ImageWarningRead(
                code="duplicate_image",
                message=f"The same photo is already used by product #{duplicate.id} ({duplicate.name}).",
            )
        )

    if screen_photo(data) == "failed":
        warnings.append(ImageWarningRead(code="photo_not_checked", message=NOT_CHECKED_MESSAGE))
    # The original bytes are stored untouched; their hash is what integrity checks compare against.
    product.image_path = save_image(data, info, get_storage(), "products")
    product.image_sha256 = info.sha256
    activity.record(db, events.PRODUCT_PHOTO_UPLOADED, user.id, detail=product.name)
    db.commit()
    db.refresh(product)
    return ProductImageResult(product=ProductRead.model_validate(product), warnings=warnings)


@router.get("/{product_id}/photo", **binary_route(*UPLOADED_IMAGE, description="The original photo."))
def get_product_photo(
    product_id: PathId, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Response:
    """The original photo exactly as it was uploaded (the create page shows it when a saved draft is reopened)."""
    product = _get_product(db, user, product_id)
    key = product.image_path
    data = get_storage().get(key) if key else None
    if key is None or data is None:
        raise HTTPException(status_code=404, detail="This product has no photo")
    media_type = CONTENT_TYPES.get("." + key.rsplit(".", 1)[-1], "application/octet-stream")
    return Response(content=data, media_type=media_type, headers={"Cache-Control": "private, no-cache"})


@router.get("/{product_id}/readiness", response_model=Readiness)
def product_readiness(
    product_id: PathId, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Readiness:
    """Say which facts are missing before an ad can be made."""
    product = _get_product(db, user, product_id)
    issues = check_product(product, product.brand)
    return Readiness(
        can_generate=not blocked_for(issues, "generation"),
        can_render=not blocked_for(issues, "rendering"),
        issues=[ReadinessIssue(**asdict(issue)) for issue in issues],
    )


@router.post("/{product_id}/generate-copy", response_model=GeneratedCopyRead)
def generate_product_copy(
    product_id: PathId,
    payload: GenerateCopyRequest | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> GeneratedCopyRead:
    """Write the description, headline, tagline and button text from the entered facts.

    Nothing is saved: the user reviews the text first. If AI writing is unavailable
    or invents facts, plain template text is returned and labelled source "basic".
    """
    product = _get_product(db, user, product_id)
    issues = check_product(product, product.brand)
    if blocked_for(issues, "generation"):
        raise HTTPException(
            status_code=422,
            detail={
                "message": "The product is not ready for text generation.",
                "issues": [asdict(i) for i in issues if i.blocks == "generation"],
            },
        )
    language = (payload or GenerateCopyRequest()).language
    facts = facts_from_product(product, product.brand)
    copy = generate_copy(facts, providers_from_settings(get_settings()), language)
    activity.record(db, events.COPY_GENERATED, user.id, detail=f"{product.name} ({copy.source})")
    db.commit()
    return GeneratedCopyRead(
        description=copy.description,
        headline=copy.headline,
        tagline=copy.tagline,
        cta=copy.cta,
        source=copy.source,
        language=copy.language,
        warnings=copy.warnings,
        issues=[GroundingIssueRead(**asdict(i)) for i in copy.issues],
    )
