"""Product routes: create, list, read, change, archive, restore, photo upload, readiness and generated copy.

HTTP only: each route reads the request, calls one CatalogueService method (app/services/catalogue.py) and maps the
result. A product belongs to the user who owns its brand; others get 404.
"""

from fastapi import APIRouter, File, Query, Response, UploadFile

from app.api.v1.common import UPLOADED_IMAGE, Offset, PathId, QueryId, binary_route, read_upload
from app.api.v1.deps import Catalogue, SignedIn, Verified
from app.api.v1.limits import by_user, limit
from app.db.models import User
from app.domain.rate_limits import AI
from app.schemas.profiles import (
    GenerateCopyRequest,
    GeneratedCopyRead,
    ProductCreate,
    ProductImageResult,
    ProductRead,
    ProductUpdate,
    Readiness,
)

router = APIRouter(prefix="/products", tags=["products"])


@router.post("", response_model=ProductRead, status_code=201)
def create_product(payload: ProductCreate, catalogue: Catalogue, user: User = Verified) -> ProductRead:
    """Create a product under one of the signed-in user's brands."""
    return catalogue.create_product(user.id, payload)


@router.get("", response_model=list[ProductRead])
def list_products(
    catalogue: Catalogue,
    brand_id: QueryId = None,
    include_archived: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: Offset = 0,
    user: User = SignedIn,
) -> list[ProductRead]:
    """List the signed-in user's products, optionally for one brand or including archived ones."""
    return catalogue.list_products(
        user.id, brand_id=brand_id, include_archived=include_archived, limit=limit, offset=offset
    )


@router.get("/{product_id}", response_model=ProductRead)
def get_product(product_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> ProductRead:
    """Return one of the signed-in user's products."""
    return catalogue.get_product(user.id, product_id)


@router.patch("/{product_id}", response_model=ProductRead)
def update_product(
    product_id: PathId, payload: ProductUpdate, catalogue: Catalogue, user: User = SignedIn
) -> ProductRead:
    """Change a product's facts; prices and units are normalised."""
    return catalogue.update_product(user.id, product_id, payload)


@router.post("/{product_id}/archive", response_model=ProductRead)
def archive_product(product_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> ProductRead:
    """Archive a product: hidden from lists, kept for the ads that use it."""
    return catalogue.archive_product(user.id, product_id)


@router.post("/{product_id}/restore", response_model=ProductRead)
def restore_product(product_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> ProductRead:
    """Bring an archived product back."""
    return catalogue.restore_product(user.id, product_id)


@router.post("/{product_id}/image", response_model=ProductImageResult, dependencies=[limit(AI, by_user)])
def upload_product_image(
    product_id: PathId, catalogue: Catalogue, file: UploadFile = File(...), user: User = SignedIn
) -> ProductImageResult:
    """Upload the original product photo after checking it; the bytes are stored unchanged."""
    return catalogue.upload_product_photo(user.id, product_id, read_upload(file))


@router.get("/{product_id}/photo", **binary_route(*UPLOADED_IMAGE, description="The original photo."))
def get_product_photo(product_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> Response:
    """The original photo exactly as it was uploaded (the create page shows it when a saved draft is reopened)."""
    picture = catalogue.product_photo(user.id, product_id)
    headers = {"Cache-Control": "private, no-cache"}
    return Response(content=picture.data, media_type=picture.media_type, headers=headers)


@router.get("/{product_id}/readiness", response_model=Readiness)
def product_readiness(product_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> Readiness:
    """Say which facts are missing before an ad can be made."""
    return catalogue.readiness(user.id, product_id)


@router.post("/{product_id}/generate-copy", response_model=GeneratedCopyRead, dependencies=[limit(AI, by_user)])
def generate_product_copy(
    product_id: PathId, catalogue: Catalogue, payload: GenerateCopyRequest | None = None, user: User = SignedIn
) -> GeneratedCopyRead:
    """Write the description, headline, tagline and button text from the entered facts.

    Nothing is saved: the user reviews the text first. If AI writing is unavailable
    or invents facts, plain template text is returned and labelled source "basic".
    """
    return catalogue.generate_copy(user.id, product_id, (payload or GenerateCopyRequest()).language)
