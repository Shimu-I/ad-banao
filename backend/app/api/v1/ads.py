"""Ads: create a draft from a product, read it, change it, check, approve and fetch its picture.

HTTP only: each route reads the request, calls one AdService method (app/services/ads.py) and maps the result.
An ad belongs to the workspace of its product; from any other it is a 404, as if it did not exist.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Query, Response
from fastapi.responses import JSONResponse

from app.api.v1.common import UPLOADED_IMAGE, PathId, binary_route, picture_response
from app.api.v1.deps import Ads, Background, Opinions, SignedIn, Verified
from app.api.v1.job_answers import JOB_ANSWER, accepted
from app.api.v1.limits import by_user, limit
from app.db.models import User
from app.domain.rate_limits import AI
from app.schemas.ads import (
    AdAiBackground,
    AdCreate,
    AdFix,
    AdFixRead,
    AdListQuery,
    AdPage,
    AdRead,
    AdRewrite,
    AdUpdate,
    AdVersionPage,
    AdWordsRead,
    PictureReading,
    VerificationRead,
)
from app.schemas.pagination import CursorQuery

router = APIRouter(tags=["ads"])


@router.post(
    "/products/{product_id}/ads",
    operation_id="create_ad",
    response_model=AdRead,
    status_code=201,
    responses=JOB_ANSWER,
    dependencies=[limit(AI, by_user)],
)
def create_ad(
    product_id: PathId, ads: Ads, background: Background, payload: AdCreate | None = None, user: User = Verified
) -> AdRead | JSONResponse:
    """Write the ad text from the product's facts (unless the user gave it), draw the ad and save it as a draft."""
    command = payload or AdCreate()
    if background is not None:
        return accepted(background.create_draft(user.id, product_id, command))
    return ads.create_draft(user.id, product_id, command)


@router.get("/ads", operation_id="list_ads", response_model=AdPage)
def list_ads(query: Annotated[AdListQuery, Query()], ads: Ads, user: User = SignedIn) -> AdPage:
    """One page of the signed-in user's ads, newest first; of one product or in one status when asked."""
    return ads.list_owned(user.id, query)


@router.get("/ads/{ad_id}", operation_id="get_ad", response_model=AdRead)
def get_ad(ad_id: PathId, ads: Ads, user: User = SignedIn) -> AdRead:
    """Return one of the signed-in user's ads."""
    return ads.get(user.id, ad_id)


@router.get(
    "/ads/{ad_id}/image",
    operation_id="get_ad_image",
    **binary_route("image/png", description="The rendered ad.", linked=True),
)
def get_ad_image(ad_id: PathId, ads: Ads, user: User = SignedIn) -> Response:
    """Return the ad's rendered PNG."""
    picture = ads.image(user.id, ad_id)
    return picture_response(picture)


@router.patch("/ads/{ad_id}", operation_id="update_ad", response_model=AdRead, responses=JOB_ANSWER)
def update_ad(
    ad_id: PathId, payload: AdUpdate, ads: Ads, background: Background, user: User = SignedIn
) -> AdRead | JSONResponse:
    """Change the words or the choices and draw the ad again. An approved ad goes back to draft."""
    if background is not None:
        return accepted(background.edit(user.id, ad_id, payload))
    return ads.edit(user.id, ad_id, payload)


@router.get(
    "/ai/backgrounds", operation_id="list_ai_backgrounds", response_model=None
)  # a plain dict, as before; no response model
def ai_background_options(ads: Ads, user: User = SignedIn) -> dict[str, Any]:
    """Whether AI backgrounds are switched on for this site, and the moods to choose from."""
    return ads.background_options()


@router.post(
    "/ads/{ad_id}/ai-background",
    operation_id="create_ai_background",
    response_model=AdRead,
    responses=JOB_ANSWER,
    dependencies=[limit(AI, by_user)],
)
def make_ai_background(
    ad_id: PathId, payload: AdAiBackground, ads: Ads, background: Background, user: User = Verified
) -> AdRead | JSONResponse:
    """Paint a creative background for this ad with an AI and use it. The photo, words and price are not touched."""
    if background is not None:
        return accepted(background.set_ai_background(user.id, ad_id, payload))
    return ads.set_ai_background(user.id, ad_id, payload)


@router.get(
    "/ads/{ad_id}/background",
    operation_id="get_ad_background",
    **binary_route(*UPLOADED_IMAGE, description="The AI background.", linked=True),
)
def ad_background_image(ad_id: PathId, ads: Ads, user: User = SignedIn) -> Response:
    """The AI background of this ad (only for its owner)."""
    picture = ads.background_image(user.id, ad_id)
    return picture_response(picture, "private, max-age=3600")


@router.post(
    "/ads/{ad_id}/rewrite",
    operation_id="rewrite_ad_text",
    response_model=AdRead,
    responses=JOB_ANSWER,
    dependencies=[limit(AI, by_user)],
)
def rewrite_ad_text(
    ad_id: PathId, payload: AdRewrite, ads: Ads, background: Background, user: User = Verified
) -> AdRead | JSONResponse:
    """Ask an AI for new wording of one text and draw the ad again.

    If no AI answers (no key, free limit reached, or its text invented facts) nothing changes and we say so:
    the basic template text is never passed off as a rewrite. The ad goes back to draft like any other edit.
    """
    if background is not None:
        return accepted(background.rewrite_field(user.id, ad_id, payload))
    return ads.rewrite_field(user.id, ad_id, payload)


@router.post("/ads/{ad_id}/verify", operation_id="verify_ad", response_model=VerificationRead)
def verify_ad_route(ad_id: PathId, ads: Ads, user: User = SignedIn) -> VerificationRead:
    """Check the ad against the product's details. Problems mark it "needs_fix"; a clean result marks it "verified"."""
    return ads.verify(user.id, ad_id)


@router.post("/ads/{ad_id}/fix", operation_id="fix_ad", response_model=AdFixRead, dependencies=[limit(AI, by_user)])
def fix_ad(ad_id: PathId, ads: Ads, payload: AdFix | None = None, user: User = Verified) -> AdFixRead:
    """Repair what the checks find, in at most two rounds: prices, discount, brand, unsupported claims, colours, places.

    A repaired ad is a new version, checked and not approved. Words that have to change are written by an AI when one
    is set up, else from the product's details; the price always comes from the product.
    """
    return ads.fix(user.id, ad_id, payload or AdFix())


@router.get("/ads/{ad_id}/verification", operation_id="get_ad_verification", response_model=VerificationRead)
def get_verification(ad_id: PathId, ads: Ads, user: User = SignedIn) -> VerificationRead:
    """The latest check of this ad. "current" is False once the ad has been edited since."""
    return ads.latest_verification(user.id, ad_id)


@router.get("/ads/{ad_id}/words", operation_id="get_ad_words", response_model=AdWordsRead)
def get_ad_words(ad_id: PathId, ads: Ads, user: User = SignedIn) -> AdWordsRead:
    """Where the ad's picture has words, for a browser that reads them back (POST .../findings)."""
    return ads.words(user.id, ad_id)


@router.post(
    "/ads/{ad_id}/versions/{version_no}/findings", operation_id="add_ad_findings", response_model=VerificationRead
)
def add_ad_findings(
    ad_id: PathId, version_no: PathId, payload: PictureReading, ads: Ads, user: User = SignedIn
) -> VerificationRead:
    """Add to the latest check what a browser read in the picture. The server compares it with the ad's words.

    It is advice only: it changes neither the result of the check nor an approval.
    """
    return ads.read_back(user.id, ad_id, version_no, payload)


@router.post(
    "/ads/{ad_id}/versions/{version_no}/opinion",
    operation_id="ask_ad_opinion",
    response_model=VerificationRead,
    responses=JOB_ANSWER,
    dependencies=[limit(AI, by_user)],
)
def ask_ad_opinion(
    ad_id: PathId, version_no: PathId, opinions: Opinions, background: Background, user: User = Verified
) -> VerificationRead | JSONResponse:
    """Have an AI look at the finished picture and add its opinion to the latest check: tone, focus, tidiness, buyers.

    It is advice only. 503 when no AI can answer now; nothing changes then. A version is asked about once.
    """
    if background is not None:
        return accepted(background.give_opinion(user.id, ad_id, version_no))
    return opinions.give(user.id, ad_id, version_no)


@router.post("/ads/{ad_id}/approve", operation_id="approve_ad", response_model=AdRead)
def approve_ad(ad_id: PathId, ads: Ads, user: User = Verified) -> AdRead:
    """Approve the current version. Allowed only when the latest check covers this version and found nothing."""
    return ads.approve(user.id, ad_id)


@router.get(
    "/ads/{ad_id}/download",
    operation_id="download_ad",
    **binary_route("image/png", description="The approved ad as a file."),
)
def download_ad(ad_id: PathId, ads: Ads, user: User = SignedIn) -> Response:
    """The finished picture as a file, only while the current version is approved."""
    picture = ads.download(user.id, ad_id)
    headers = {
        "Content-Disposition": f'attachment; filename="{picture.filename}"',
        "Cache-Control": "private, no-store",
    }
    return Response(content=picture.data, media_type=picture.media_type, headers=headers)


@router.get("/ads/{ad_id}/versions", operation_id="list_ad_versions", response_model=AdVersionPage)
def list_ad_versions(
    ad_id: PathId, query: Annotated[CursorQuery, Query()], ads: Ads, user: User = SignedIn
) -> AdVersionPage:
    """One page of the ad's history, newest first. Every edit is a version; an approval belongs to one of them."""
    return ads.history(user.id, ad_id, query)


@router.get(
    "/ads/{ad_id}/versions/{version_no}/image",
    operation_id="get_ad_version_image",
    **binary_route("image/png", description="The picture of this version.", linked=True),
)
def get_ad_version_image(
    ad_id: PathId,
    version_no: PathId,
    ads: Ads,
    direct: Annotated[bool, Query(description="Always send the bytes, never a link to the bucket.")] = False,
    user: User = SignedIn,
) -> Response:
    """Return the picture of one version of the ad."""
    picture = ads.version_image(user.id, ad_id, version_no, direct=direct)
    return picture_response(picture, "private, max-age=3600")


@router.post("/ads/{ad_id}/versions/{version_no}/revert", operation_id="revert_ad", response_model=AdRead)
def revert_ad(ad_id: PathId, version_no: PathId, ads: Ads, user: User = SignedIn) -> AdRead:
    """Go back to an earlier version by copying it into a new one, which has to be checked and approved again."""
    return ads.revert(user.id, ad_id, version_no)
