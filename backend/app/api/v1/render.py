"""What the renderer can draw, and previews of ads that are not saved yet.

HTTP only. The spec and the background pictures are the same for everybody and need no sign-in; a preview shows an ad
of the caller's workspace.
"""

from typing import Annotated

from fastapi import APIRouter, Header, Response

from app.api.v1.common import binary_route, picture_response
from app.api.v1.deps import Ads, SignedIn
from app.api.v1.limits import by_user, limit
from app.db.models import User
from app.domain.rate_limits import PREVIEW
from app.schemas.ads import AdPreview
from app.schemas.render import RenderSpec
from app.services import render_spec

router = APIRouter(prefix="/render", tags=["render"])


def _is_known(if_none_match: str | None, etag: str) -> bool:
    """Whether the browser already has this version; a proxy that compresses the answer marks the tag as weak (W/)."""
    known = {tag.strip().removeprefix("W/") for tag in (if_none_match or "").split(",")}
    return bool(known & {etag, "*"})


@router.get(
    "/spec",
    operation_id="get_render_spec",
    response_model=RenderSpec,
    responses={304: {"description": "The version named in If-None-Match is still the current one."}},
)
def get_render_spec(response: Response, if_none_match: Annotated[str | None, Header()] = None) -> RenderSpec | Response:
    """Sizes, arrangements, colour sets, backgrounds, fonts and limits of the renderer."""
    spec = render_spec.render_spec()
    # Private: an answer may carry the CSRF cookie of one browser, so no shared cache may keep it.
    headers = {"ETag": f'"{spec.version}"', "Cache-Control": "private, max-age=300"}
    if _is_known(if_none_match, headers["ETag"]):
        return Response(status_code=304, headers=headers)
    response.headers.update(headers)
    return spec


@router.get(
    "/background",
    operation_id="get_render_background",
    **binary_route("image/jpeg", description="A small copy of the background."),
)
def get_render_background(key: str) -> Response:
    """One of the backgrounds the spec lists."""
    return picture_response(render_spec.background_thumbnail(key), "private, max-age=86400")


@router.post(
    "/preview",
    operation_id="preview_ad",
    dependencies=[limit(PREVIEW, by_user)],
    **binary_route("image/png", description="The ad with the changes, at most 600 pixels on its longer side."),
)
def preview_ad(payload: AdPreview, ads: Ads, user: User = SignedIn) -> Response:
    """Draw an ad with changes that are not saved. The words, choices and layout are those of PATCH /ads/{id}."""
    return picture_response(ads.preview(user.id, payload), "private, no-store")
