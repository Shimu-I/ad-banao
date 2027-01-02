"""Product routes: create, list, read, change, archive, restore, photo upload, readiness and generated copy.

HTTP only: each route reads the request, calls one method of CatalogueService (app/services/catalogue.py) or, for the
photo without its background, of CutoutService (app/services/cutouts.py), and maps the result. A product of another
workspace looks exactly like a missing one (404).
"""

from typing import Annotated

from fastapi import APIRouter, File, Form, Query, Response, UploadFile

from app.api.v1.common import UPLOADED_IMAGE, PathId, binary_route, created_links, picture_response, read_upload
from app.api.v1.deps import Catalogue, Cutouts, SignedIn, Verified
from app.api.v1.limits import by_user, limit
from app.db.models import User
from app.domain.rate_limits import AI
from app.schemas.profiles import (
    GenerateCopyRequest,
    GeneratedCopyRead,
    ProductCreate,
    ProductImageResult,
    ProductListQuery,
    ProductPage,
    ProductRead,
    ProductUpdate,
    Readiness,
)

router = APIRouter(prefix="/products", tags=["products"])


@router.post(
    "",
    operation_id="create_product",
    response_model=ProductRead,
    status_code=201,
    responses=created_links("product_id", "get_product", "update_product"),
)
def create_product(payload: ProductCreate, catalogue: Catalogue, user: User = Verified) -> ProductRead:
    """Create a product under one of the signed-in user's brands."""
    return catalogue.create_product(user.id, payload)


@router.get("", operation_id="list_products", response_model=ProductPage)
def list_products(
    query: Annotated[ProductListQuery, Query()], catalogue: Catalogue, user: User = SignedIn
) -> ProductPage:
    """One page of the signed-in user's products, optionally for one brand or including archived ones."""
    return catalogue.list_products(user.id, query)


@router.get("/{product_id}", operation_id="get_product", response_model=ProductRead)
def get_product(product_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> ProductRead:
    """Return one of the signed-in user's products."""
    return catalogue.get_product(user.id, product_id)


@router.patch("/{product_id}", operation_id="update_product", response_model=ProductRead)
def update_product(
    product_id: PathId, payload: ProductUpdate, catalogue: Catalogue, user: User = SignedIn
) -> ProductRead:
    """Change a product's facts; prices and units are normalised."""
    return catalogue.update_product(user.id, product_id, payload)


@router.post("/{product_id}/archive", operation_id="archive_product", response_model=ProductRead)
def archive_product(product_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> ProductRead:
    """Archive a product: hidden from lists, kept for the ads that use it."""
    return catalogue.archive_product(user.id, product_id)


@router.post("/{product_id}/restore", operation_id="restore_product", response_model=ProductRead)
def restore_product(product_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> ProductRead:
    """Bring an archived product back."""
    return catalogue.restore_product(user.id, product_id)


@router.post(
    "/{product_id}/image",
    operation_id="upload_product_image",
    response_model=ProductImageResult,
    dependencies=[limit(AI, by_user)],
)
def upload_product_image(
    product_id: PathId, catalogue: Catalogue, file: UploadFile = File(...), user: User = Verified
) -> ProductImageResult:
    """Upload the original product photo after checking it; the bytes are stored unchanged."""
    return catalogue.upload_product_photo(user.id, product_id, read_upload(file))


@router.get(
    "/{product_id}/photo",
    operation_id="get_product_photo",
    **binary_route(*UPLOADED_IMAGE, description="The original photo.", linked=True),
)
def get_product_photo(
    product_id: PathId,
    catalogue: Catalogue,
    direct: Annotated[bool, Query(description="Always send the bytes, never a link to the bucket.")] = False,
    user: User = SignedIn,
) -> Response:
    """The original photo exactly as it was uploaded (the create page shows it when a saved draft is reopened)."""
    picture = catalogue.product_photo(user.id, product_id, direct=direct)
    return picture_response(picture)


@router.post(
    "/{product_id}/cutout",
    operation_id="upload_product_cutout",
    response_model=ProductRead,
    dependencies=[limit(AI, by_user)],
)
def upload_product_cutout(
    product_id: PathId,
    cutouts: Cutouts,
    photo_sha256: Annotated[
        str, Form(pattern=r"^[0-9a-f]{64}$", description="`image_sha256` of the photo it was made from.")
    ],
    file: UploadFile = File(...),
    user: User = Verified,
) -> ProductRead:
    """Remove the background of the product's photo. Only the clear parts of the upload count, not its colours."""
    return cutouts.add(user.id, product_id, read_upload(file), photo_sha256)


@router.get(
    "/{product_id}/cutout",
    operation_id="get_product_cutout",
    **binary_route("image/png", description="The photo without its background.", linked=True),
)
def get_product_cutout(product_id: PathId, cutouts: Cutouts, user: User = SignedIn) -> Response:
    """The product's photo without its background."""
    return picture_response(cutouts.picture(user.id, product_id))


@router.get("/{product_id}/readiness", operation_id="get_product_readiness", response_model=Readiness)
def product_readiness(product_id: PathId, catalogue: Catalogue, user: User = SignedIn) -> Readiness:
    """Say which facts are missing before an ad can be made."""
    return catalogue.readiness(user.id, product_id)


@router.post(
    "/{product_id}/generate-copy",
    operation_id="generate_product_copy",
    response_model=GeneratedCopyRead,
    dependencies=[limit(AI, by_user)],
)
def generate_product_copy(
    product_id: PathId, catalogue: Catalogue, payload: GenerateCopyRequest | None = None, user: User = Verified
) -> GeneratedCopyRead:
    """Write the description, headline, tagline and button text from the entered facts.

    Nothing is saved: the user reviews the text first. If AI writing is unavailable
    or invents facts, plain template text is returned and labelled source "basic".
    """
    return catalogue.generate_copy(user.id, product_id, (payload or GenerateCopyRequest()).language)
