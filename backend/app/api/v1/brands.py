"""Brand routes: create, list, read, change, archive, restore, and the brand logo."""

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.common import (
    NOT_CHECKED_MESSAGE,
    UPLOADED_IMAGE,
    Offset,
    PathId,
    binary_route,
    image_error,
    read_upload,
    reject_bad_words,
    screen_photo,
)
from app.api.v1.deps import FileStorage, Resources, get_current_user, get_verified_user
from app.db import activity
from app.db.models import Brand, User
from app.db.session import get_db
from app.domain import events
from app.domain.images import CONTENT_TYPES, MIN_SIDE_LOGO, ImageRejected, inspect_image, save_image
from app.schemas.profiles import (
    BrandCreate,
    BrandLogoResult,
    BrandRead,
    BrandUpdate,
    ImageWarningRead,
)

router = APIRouter(prefix="/brands", tags=["brands"])


def _get_brand(db: Session, user: User, brand_id: int) -> Brand:
    """Another user's brand looks exactly like a missing one (404), so ids reveal nothing."""
    brand = db.get(Brand, brand_id)
    if brand is None or brand.user_id != user.id:
        raise HTTPException(status_code=404, detail="Brand not found")
    return brand


def _ensure_name_free(db: Session, user: User, name: str, exclude_id: int | None = None) -> None:
    stmt = select(Brand.id).where(
        Brand.user_id == user.id,
        func.lower(Brand.name) == name.lower(),
        Brand.is_archived.is_(False),
    )
    if exclude_id is not None:
        stmt = stmt.where(Brand.id != exclude_id)
    if db.scalar(stmt.limit(1)) is not None:
        raise HTTPException(status_code=409, detail="A brand with this name already exists")


def _ensure_editable(brand: Brand) -> None:
    if brand.is_archived:
        raise HTTPException(status_code=409, detail="Brand is archived; restore it first")


@router.post("", response_model=BrandRead, status_code=201)
def create_brand(payload: BrandCreate, db: Session = Depends(get_db), user: User = Depends(get_verified_user)) -> Brand:
    """Create a brand owned by the signed-in user."""
    _ensure_name_free(db, user, payload.name)
    reject_bad_words("brand details", payload.name, payload.tone_notes)
    brand = Brand(user_id=user.id, **payload.model_dump())
    db.add(brand)
    db.flush()
    activity.record(db, events.BRAND_CREATED, user.id, detail=brand.name)
    db.commit()
    db.refresh(brand)
    return brand


@router.get("", response_model=list[BrandRead])
def list_brands(
    include_archived: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: Offset = 0,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[Brand]:
    """List the signed-in user's brands, optionally including archived ones."""
    stmt = select(Brand).where(Brand.user_id == user.id).order_by(Brand.id).limit(limit).offset(offset)
    if not include_archived:
        stmt = stmt.where(Brand.is_archived.is_(False))
    return list(db.scalars(stmt))


@router.get("/{brand_id}", response_model=BrandRead)
def get_brand(brand_id: PathId, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Brand:
    """Return one of the signed-in user's brands."""
    return _get_brand(db, user, brand_id)


@router.patch("/{brand_id}", response_model=BrandRead)
def update_brand(
    brand_id: PathId,
    payload: BrandUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Brand:
    """Change a brand's name, colours, fonts or tone notes."""
    brand = _get_brand(db, user, brand_id)
    _ensure_editable(brand)
    changes = payload.model_dump(exclude_unset=True)
    reject_bad_words("brand details", changes.get("name"), changes.get("tone_notes"))
    if "name" in changes and changes["name"].lower() != brand.name.lower():
        _ensure_name_free(db, user, changes["name"], exclude_id=brand.id)
    for field, value in changes.items():
        setattr(brand, field, value)
    activity.record(db, events.BRAND_UPDATED, user.id, detail=brand.name)
    db.commit()
    db.refresh(brand)
    return brand


@router.post("/{brand_id}/archive", response_model=BrandRead)
def archive_brand(brand_id: PathId, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Brand:
    """Archive a brand: hidden from lists, kept for the ads that use it."""
    # Archived rather than deleted: products and ads keep pointing at it.
    brand = _get_brand(db, user, brand_id)
    brand.is_archived = True
    activity.record(db, events.BRAND_ARCHIVED, user.id, detail=brand.name)
    db.commit()
    db.refresh(brand)
    return brand


@router.post("/{brand_id}/restore", response_model=BrandRead)
def restore_brand(brand_id: PathId, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Brand:
    """Bring an archived brand back."""
    brand = _get_brand(db, user, brand_id)
    if brand.is_archived:
        _ensure_name_free(db, user, brand.name, exclude_id=brand.id)
    brand.is_archived = False
    activity.record(db, events.BRAND_RESTORED, user.id, detail=brand.name)
    db.commit()
    db.refresh(brand)
    return brand


@router.get("/{brand_id}/logo", **binary_route(*UPLOADED_IMAGE, description="The brand logo."))
def get_logo(
    brand_id: PathId, storage: FileStorage, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Response:
    """Return the brand's logo image."""
    brand = _get_brand(db, user, brand_id)
    key = brand.logo_path
    data = storage.get(key) if key else None
    if key is None or data is None:
        raise HTTPException(status_code=404, detail="This brand has no logo")
    media_type = CONTENT_TYPES.get("." + key.rsplit(".", 1)[-1], "application/octet-stream")
    return Response(content=data, media_type=media_type, headers={"Cache-Control": "private, no-cache"})


@router.post("/{brand_id}/logo", response_model=BrandLogoResult)
def upload_logo(
    brand_id: PathId,
    resources: Resources,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> BrandLogoResult:
    """Upload a brand logo after checking the image."""
    brand = _get_brand(db, user, brand_id)
    _ensure_editable(brand)
    data = read_upload(file)
    try:
        info = inspect_image(data, min_side=MIN_SIDE_LOGO, reject_below=MIN_SIDE_LOGO)
    except ImageRejected as exc:
        raise image_error(exc) from exc
    checked = screen_photo(resources.settings, data)
    brand.logo_path = save_image(data, info, resources.storage, "brands")
    activity.record(db, events.BRAND_LOGO_UPLOADED, user.id, detail=brand.name)
    db.commit()
    db.refresh(brand)
    warnings = [ImageWarningRead(code=w.code, message=w.message) for w in info.warnings]
    if checked == "failed":
        warnings.append(ImageWarningRead(code="photo_not_checked", message=NOT_CHECKED_MESSAGE))
    return BrandLogoResult(brand=BrandRead.model_validate(brand), warnings=warnings)
