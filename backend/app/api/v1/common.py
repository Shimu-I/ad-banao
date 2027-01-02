"""Helpers shared by the routers."""

from typing import Annotated, Any

from fastapi import Path, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse

from app.domain.images import MAX_BYTES
from app.domain.sentences import say
from app.schemas.types import MAX_ID
from app.services.uploads import Picture

PathId = Annotated[int, Path(ge=1, le=MAX_ID)]
"""An id in the URL path; out of range is 422, never a database error (REG-014)."""


def _nul_place(value: object, place: tuple[str | int, ...]) -> tuple[str | int, ...] | None:
    """Where the first text with a NUL character sits inside a parsed JSON value, or None."""
    waiting = [(value, place)]
    while waiting:
        item, at = waiting.pop()
        if isinstance(item, str) and "\x00" in item:
            return at
        if isinstance(item, dict):
            waiting += [part for key, inner in item.items() for part in ((key, (*at, "key")), (inner, (*at, key)))]
        elif isinstance(item, list):
            waiting += [(inner, (*at, index)) for index, inner in enumerate(item)]
    return None


async def refuse_nul_characters(request: Request) -> None:
    """Refuse text PostgreSQL cannot store (REG-031); every router runs this, so no field has to remember it.

    Raises:
        RequestValidationError: A query value or a text in the JSON body holds a NUL character.
    """
    found = _nul_place(dict(request.query_params), ("query",))
    if found is None and "json" in request.headers.get("content-type", ""):
        try:
            found = _nul_place(await request.json(), ("body",))
        except (ValueError, RecursionError):
            return  # not JSON at all: the route itself says so, when it reads a body
    if found is not None:
        raise RequestValidationError([{"type": "nul_character", "loc": found, "msg": say("form.nul")}])


def binary_route(*media_types: str, description: str, linked: bool = False) -> dict[str, Any]:
    """Route settings for an answer that is a file, so the OpenAPI document names its real media types.

    Args:
        *media_types: What the 200 answer can be, such as "image/png".
        description: What the file is.
        linked: True when the answer can also be a redirect to the bucket (see picture_response).

    Returns:
        Keyword arguments for the route decorator.
    """
    content: dict[str, Any] = {media: {"schema": {"type": "string", "format": "binary"}} for media in media_types}
    responses: dict[int, dict[str, Any]] = {200: {"description": description, "content": content}}
    if linked:
        location = {"description": "The signed address.", "schema": {"type": "string", "format": "uri"}}
        responses[307] = {
            "description": "The file is in a bucket; the address works for 5 minutes.",
            "headers": {"Location": location},
        }
    return {"response_class": Response, "responses": responses}


def picture_response(picture: Picture, cache_control: str = "private, no-cache") -> Response:
    """Send a stored picture, or the browser to its signed address when it is in a bucket (ADR 0035).

    The redirect itself is never kept: its address stops working after a few minutes.
    """
    if picture.link:
        return RedirectResponse(picture.link, headers={"Cache-Control": "private, no-store"})
    headers = {"Cache-Control": cache_control}
    if picture.etag:
        headers["ETag"] = f'"{picture.etag}"'
    return Response(content=picture.data, media_type=picture.media_type, headers=headers)


def created_links(parameter: str, *operations: str) -> dict[int | str, dict[str, Any]]:
    """What a client can do next with the thing it just created, as OpenAPI links on the 201 answer (API-FUZZ-002).

    Args:
        parameter: The path parameter that takes the new id, such as "brand_id".
        *operations: The `operation_id` of each route that takes it.

    Returns:
        The `responses` argument for the route decorator.
    """
    target = {"parameters": {parameter: "$response.body#/id"}}
    return {201: {"links": {operation: {"operationId": operation, **target} for operation in operations}}}


UPLOADED_IMAGE = ("image/jpeg", "image/png", "image/webp")
"""The media types an uploaded picture is served back as (see app.domain.images.CONTENT_TYPES)."""


def read_upload(file: UploadFile) -> bytes:
    """Read an upload without loading more than the size limit (plus one byte to detect overflow)."""
    return file.file.read(MAX_BYTES + 1)
