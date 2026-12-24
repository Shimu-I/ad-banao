"""Ads: create a draft from a product, read it, change it, check, approve and fetch its picture.

HTTP only: each route reads the request, calls one AdService method (app/services/ads.py) and maps the result.
A draft belongs to the user who owns the product's brand; others get 404, as if it did not exist.
"""

from typing import Any

from fastapi import APIRouter, Depends, Query, Response

from app.api.v1.common import UPLOADED_IMAGE, Offset, PathId, QueryId, binary_route
from app.api.v1.deps import Ads, get_current_user, get_verified_user
from app.db.models import User
from app.schemas.ads import AdAiBackground, AdCreate, AdRead, AdRewrite, AdUpdate, VerificationRead

router = APIRouter(tags=["ads"])

SignedIn = Depends(get_current_user)
Verified = Depends(get_verified_user)


@router.post("/products/{product_id}/ads", response_model=AdRead, status_code=201)
def create_ad(product_id: PathId, ads: Ads, payload: AdCreate | None = None, user: User = Verified) -> AdRead:
    """Write the ad text from the product's facts (unless the user gave it), draw the ad and save it as a draft."""
    return ads.create_draft(user.id, product_id, payload or AdCreate())


@router.get("/ads", response_model=list[AdRead])
def list_ads(
    ads: Ads,
    product_id: QueryId = None,
    limit: int = Query(50, ge=1, le=200),
    offset: Offset = 0,
    user: User = SignedIn,
) -> list[AdRead]:
    """The signed-in user's ads, newest first."""
    return ads.list_owned(user.id, product_id=product_id, limit=limit, offset=offset)


@router.get("/ads/{ad_id}", response_model=AdRead)
def get_ad(ad_id: PathId, ads: Ads, user: User = SignedIn) -> AdRead:
    """Return one of the signed-in user's ads."""
    return ads.get(user.id, ad_id)


@router.get("/ads/{ad_id}/image", **binary_route("image/png", description="The rendered ad."))
def get_ad_image(ad_id: PathId, ads: Ads, user: User = SignedIn) -> Response:
    """Return the ad's rendered PNG."""
    picture = ads.image(user.id, ad_id)
    headers = {"Cache-Control": "private, no-cache", "ETag": f'"{picture.etag}"'}
    return Response(content=picture.data, media_type=picture.media_type, headers=headers)


@router.patch("/ads/{ad_id}", response_model=AdRead)
def update_ad(ad_id: PathId, payload: AdUpdate, ads: Ads, user: User = SignedIn) -> AdRead:
    """Change the words or the choices and draw the ad again. An approved ad goes back to draft."""
    return ads.edit(user.id, ad_id, payload)


@router.get("/ai/backgrounds", response_model=None)  # a plain dict, as before; no response model
def ai_background_options(ads: Ads, user: User = SignedIn) -> dict[str, Any]:
    """Whether AI backgrounds are switched on for this site, and the moods to choose from."""
    return ads.background_options()


@router.post("/ads/{ad_id}/ai-background", response_model=AdRead)
def make_ai_background(ad_id: PathId, payload: AdAiBackground, ads: Ads, user: User = SignedIn) -> AdRead:
    """Paint a creative background for this ad with an AI and use it. The photo, words and price are not touched."""
    return ads.set_ai_background(user.id, ad_id, payload)


@router.get("/ads/{ad_id}/background", **binary_route(*UPLOADED_IMAGE, description="The AI background."))
def ad_background_image(ad_id: PathId, ads: Ads, user: User = SignedIn) -> Response:
    """The AI background of this ad (only for its owner)."""
    picture = ads.background_image(user.id, ad_id)
    headers = {"Cache-Control": "private, max-age=3600"}
    return Response(content=picture.data, media_type=picture.media_type, headers=headers)


@router.post("/ads/{ad_id}/rewrite", response_model=AdRead)
def rewrite_ad_text(ad_id: PathId, payload: AdRewrite, ads: Ads, user: User = SignedIn) -> AdRead:
    """Ask an AI for new wording of one text and draw the ad again.

    If no AI answers (no key, free limit reached, or its text invented facts) nothing changes and we say so:
    the basic template text is never passed off as a rewrite. The ad goes back to draft like any other edit.
    """
    return ads.rewrite_field(user.id, ad_id, payload)


@router.post("/ads/{ad_id}/verify", response_model=VerificationRead)
def verify_ad_route(ad_id: PathId, ads: Ads, user: User = SignedIn) -> VerificationRead:
    """Check the ad against the product's details. Problems mark it "needs_fix"; a clean result marks it "verified"."""
    return ads.verify(user.id, ad_id)


@router.get("/ads/{ad_id}/verification", response_model=VerificationRead)
def get_verification(ad_id: PathId, ads: Ads, user: User = SignedIn) -> VerificationRead:
    """The latest check of this ad. "current" is False once the ad has been edited since."""
    return ads.latest_verification(user.id, ad_id)


@router.post("/ads/{ad_id}/approve", response_model=AdRead)
def approve_ad(ad_id: PathId, ads: Ads, user: User = Verified) -> AdRead:
    """Approve the ad as it is now. Allowed only when the latest check covers this exact content and found nothing."""
    return ads.approve(user.id, ad_id)


@router.get("/ads/{ad_id}/download", **binary_route("image/png", description="The approved ad as a file."))
def download_ad(ad_id: PathId, ads: Ads, user: User = SignedIn) -> Response:
    """The finished picture as a file, only while the approval still matches the ad's content."""
    picture = ads.download(user.id, ad_id)
    headers = {
        "Content-Disposition": f'attachment; filename="{picture.filename}"',
        "Cache-Control": "private, no-store",
    }
    return Response(content=picture.data, media_type=picture.media_type, headers=headers)
