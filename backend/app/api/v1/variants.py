"""Three suggested ads for a brief: ask for them, look at them and pick one (P5-15).

HTTP only: each route calls one VariantService method (app/services/variants.py). What belongs to another workspace, or
is older than a day, looks exactly like something missing (404).
"""

from typing import Annotated

from fastapi import APIRouter, Path, Response
from fastapi.responses import JSONResponse

from app.api.v1.common import PathId, binary_route, picture_response
from app.api.v1.deps import Background, SignedIn, Variants, Verified
from app.api.v1.job_answers import JOB_ANSWER, accepted
from app.api.v1.limits import by_user, limit
from app.db.models import User
from app.domain.catalog import VARIANTS
from app.domain.rate_limits import AI
from app.schemas.ads import AdRead
from app.schemas.variants import DesignRead

router = APIRouter(tags=["variants"])

VariantNumber = Annotated[int, Path(ge=1, le=VARIANTS)]
"""Which of the suggestions; another number is 422, never a database error (the column is a smallint)."""


@router.post(
    "/briefs/{brief_id}/variants",
    operation_id="create_variants",
    response_model=DesignRead,
    status_code=201,
    responses=JOB_ANSWER,
    dependencies=[limit(AI, by_user)],
)
def create_variants(
    brief_id: PathId, variants: Variants, background: Background, user: User = Verified
) -> DesignRead | JSONResponse:
    """Plan and draw three ads for a brief. It takes a while: ask with `Prefer: respond-async`."""
    if background is not None:
        return accepted(background.create_variants(user.id, brief_id))
    return variants.generate(user.id, brief_id)


@router.get("/briefs/{brief_id}/variants", operation_id="get_variants", response_model=DesignRead | None)
def get_variants(brief_id: PathId, variants: Variants, user: User = SignedIn) -> DesignRead | None:
    """The newest suggestions for a brief, or null when there are none from the last 24 hours."""
    return variants.latest(user.id, brief_id)


@router.get(
    "/designs/{design_id}/variants/{number}/image",
    operation_id="get_variant_image",
    **binary_route("image/png", description="The suggested ad.", linked=True),
)
def get_variant_image(design_id: PathId, number: VariantNumber, variants: Variants, user: User = SignedIn) -> Response:
    """Return the picture of one suggestion."""
    picture = variants.image(user.id, design_id, number)
    return picture_response(picture, "private, max-age=3600")


@router.post(
    "/designs/{design_id}/variants/{number}/pick",
    operation_id="pick_variant",
    response_model=AdRead,
    status_code=201,
)
def pick_variant(design_id: PathId, number: VariantNumber, variants: Variants, user: User = Verified) -> AdRead:
    """Make an ad from one suggestion: a draft whose version 1 is what was shown. The same pick gives the same ad."""
    return variants.pick(user.id, design_id, number)
