"""Brand routes: create, list, read, change, archive, restore, and the brand logo.

HTTP only: each route reads the request, calls one CatalogueService method (app/services/catalogue.py) and maps the
result. Another user's brand looks exactly like a missing one (404).
"""

from fastapi import APIRouter, File, Query, Response, UploadFile

from app.api.v1.common import UPLOADED_IMAGE, Offset, PathId, binary_route, read_upload
from app.api.v1.deps import Catalogue, SignedIn, Verified
from app.api.v1.limits import by_user, limit
from app.db.models import User
from app.domain.rate_limits import AI
from app.schemas.profiles import BrandCreate, BrandLogoResult, BrandRead, BrandUpdate

router = APIRouter(prefix="/brands", tags=["brands"])


@router.post("", response_model=BrandRead, status_code=201)
def create_brand(payload: BrandCreate, catalogue: Catalogue, user: User = Verified) -> BrandRead:
    """Create a brand owned by the signed-in user."""
    return catalogue.create_brand(user.id, payload)


@router.get("", response_model=list[BrandRead])
def list_brands(
    catalogue: Catalogue,
    include_archived: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: Offset = 0,
    user: User = SignedIn,
) -> list[BrandRead]:
    """List the signed-in user's brands, optionally including archived ones."""
    return catalogue.list_brands(user.id, include_archived=include_archived, limit=limit, offset=offset)


@router.get("/{brand_id}", response_model=BrandRead)
def get_brand(brand_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> BrandRead:
    """Return one of the signed-in user's brands."""
    return catalogue.get_brand(user.id, brand_id)


@router.patch("/{brand_id}", response_model=BrandRead)
def update_brand(brand_id: PathId, payload: BrandUpdate, catalogue: Catalogue, user: User = SignedIn) -> BrandRead:
    """Change a brand's name, colours, fonts or tone notes."""
    return catalogue.update_brand(user.id, brand_id, payload)


@router.post("/{brand_id}/archive", response_model=BrandRead)
def archive_brand(brand_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> BrandRead:
    """Archive a brand: hidden from lists, kept for the ads that use it."""
    return catalogue.archive_brand(user.id, brand_id)


@router.post("/{brand_id}/restore", response_model=BrandRead)
def restore_brand(brand_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> BrandRead:
    """Bring an archived brand back."""
    return catalogue.restore_brand(user.id, brand_id)


@router.get("/{brand_id}/logo", **binary_route(*UPLOADED_IMAGE, description="The brand logo."))
def get_logo(brand_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> Response:
    """Return the brand's logo image."""
    picture = catalogue.brand_logo(user.id, brand_id)
    headers = {"Cache-Control": "private, no-cache"}
    return Response(content=picture.data, media_type=picture.media_type, headers=headers)


@router.post("/{brand_id}/logo", response_model=BrandLogoResult, dependencies=[limit(AI, by_user)])
def upload_logo(
    brand_id: PathId, catalogue: Catalogue, file: UploadFile = File(...), user: User = SignedIn
) -> BrandLogoResult:
    """Upload a brand logo after checking the image."""
    return catalogue.upload_logo(user.id, brand_id, read_upload(file))
