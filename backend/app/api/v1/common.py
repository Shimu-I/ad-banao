"""Helpers shared by the routers."""

from typing import Annotated, Any

from fastapi import Path, Query, Response, UploadFile

from app.domain.images import MAX_BYTES
from app.schemas.types import MAX_ID

PathId = Annotated[int, Path(ge=1, le=MAX_ID)]
"""An id in the URL path; out of range is 422, never a database error (REG-014)."""

QueryId = Annotated[int | None, Query(ge=1, le=MAX_ID)]
"""An optional id filter in the query string."""

Offset = Annotated[int, Query(ge=0, le=MAX_ID)]
"""How many rows to skip in a list."""


def binary_route(*media_types: str, description: str) -> dict[str, Any]:
    """Route settings for an answer that is a file, so the OpenAPI document names its real media types.

    Args:
        *media_types: What the 200 answer can be, such as "image/png".
        description: What the file is.

    Returns:
        Keyword arguments for the route decorator.
    """
    content: dict[str, Any] = {media: {"schema": {"type": "string", "format": "binary"}} for media in media_types}
    return {"response_class": Response, "responses": {200: {"description": description, "content": content}}}


UPLOADED_IMAGE = ("image/jpeg", "image/png", "image/webp")
"""The media types an uploaded picture is served back as (see app.domain.images.CONTENT_TYPES)."""


def read_upload(file: UploadFile) -> bytes:
    """Read an upload without loading more than the size limit (plus one byte to detect overflow)."""
    return file.file.read(MAX_BYTES + 1)
