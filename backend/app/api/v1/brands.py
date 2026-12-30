"""Brand routes: create, list, read, change, archive, restore, and the brand logo.

HTTP only: each route reads the request, calls one CatalogueService method (app/services/catalogue.py) and maps the
result. Another workspace's brand looks exactly like a missing one (404).
"""

from typing import Annotated

from fastapi import APIRouter, File, Query, Response, UploadFile

from app.api.v1.common import UPLOADED_IMAGE, PathId, binary_route, created_links, picture_response, read_upload
from app.api.v1.deps import Catalogue, SignedIn, Verified
from app.api.v1.limits import by_user, limit
from app.db.models import User
from app.domain.rate_limits import AI
from app.schemas.profiles import (
    BrandCreate,
    BrandListQuery,
    BrandLogoResult,
    BrandPage,
    BrandRead,
    BrandUpdate,
    LogoColorsRead,
)

router = APIRouter(prefix="/brands", tags=["brands"])


@router.post(
    "",
    operation_id="create_brand",
    response_model=BrandRead,
    status_code=201,
    responses=created_links("brand_id", "get_brand", "update_brand"),
)
def create_brand(payload: BrandCreate, catalogue: Catalogue, user: User = Verified) -> BrandRead:
    """Create a brand owned by the signed-in user."""
    return catalogue.create_brand(user.id, payload)


@router.get("", operation_id="list_brands", response_model=BrandPage)
def list_brands(query: Annotated[BrandListQuery, Query()], catalogue: Catalogue, user: User = SignedIn) -> BrandPage:
    """One page of the signed-in user's brands, optionally including archived ones."""
    return catalogue.list_brands(user.id, query)


@router.post("/logo-colors", operation_id="find_logo_colors", response_model=LogoColorsRead)
def find_logo_colors(catalogue: Catalogue, file: UploadFile = File(...), user: User = Verified) -> LogoColorsRead:
    """Find up to 5 colours in a logo that is not saved yet; nothing is stored."""
    return catalogue.picture_colors(read_upload(file))


@router.get("/{brand_id}", operation_id="get_brand", response_model=BrandRead)
def get_brand(brand_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> BrandRead:
    """Return one of the signed-in user's brands."""
    return catalogue.get_brand(user.id, brand_id)


@router.patch("/{brand_id}", operation_id="update_brand", response_model=BrandRead)
def update_brand(brand_id: PathId, payload: BrandUpdate, catalogue: Catalogue, user: User = SignedIn) -> BrandRead:
    """Change the fields of a brand that are sent."""
    return catalogue.update_brand(user.id, brand_id, payload)


@router.post("/{brand_id}/archive", operation_id="archive_brand", response_model=BrandRead)
def archive_brand(brand_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> BrandRead:
    """Archive a brand: hidden from lists, kept for the ads that use it."""
    return catalogue.archive_brand(user.id, brand_id)


@router.post("/{brand_id}/restore", operation_id="restore_brand", response_model=BrandRead)
def restore_brand(brand_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> BrandRead:
    """Bring an archived brand back."""
    return catalogue.restore_brand(user.id, brand_id)


@router.get(
    "/{brand_id}/logo",
    operation_id="get_brand_logo",
    **binary_route(*UPLOADED_IMAGE, description="The brand logo.", linked=True),
)
def get_logo(brand_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> Response:
    """Return the brand's logo image."""
    picture = catalogue.brand_logo(user.id, brand_id)
    return picture_response(picture)


@router.get("/{brand_id}/logo/colors", operation_id="get_brand_logo_colors", response_model=LogoColorsRead)
def get_logo_colors(brand_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> LogoColorsRead:
    """Find up to 5 colours in the brand's saved logo."""
    return catalogue.saved_logo_colors(user.id, brand_id)


@router.post(
    "/{brand_id}/logo",
    operation_id="upload_brand_logo",
    response_model=BrandLogoResult,
    dependencies=[limit(AI, by_user)],
)
def upload_logo(
    brand_id: PathId, catalogue: Catalogue, file: UploadFile = File(...), user: User = Verified
) -> BrandLogoResult:
    """Upload a brand logo after checking the image."""
    return catalogue.upload_logo(user.id, brand_id, read_upload(file))
