"""The query and the answer shared by every cursor-paged list."""

from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, WithJsonSchema

from app.domain.pagination import MAX_CURSOR, decode_cursor
from app.schemas.types import MAX_ID

T = TypeVar("T")

Cursor = Annotated[
    int,
    Field(ge=1, le=MAX_ID),
    BeforeValidator(decode_cursor),
    WithJsonSchema({"type": "string", "minLength": 1, "maxLength": MAX_CURSOR}),
]
"""The `next_cursor` of the page before, read as the id of its last row."""


class CursorQuery(BaseModel):
    """Which page of a list to return. Other parameters are refused, so `offset` cannot be ignored in silence."""

    model_config = ConfigDict(extra="forbid")

    cursor: Cursor | None = Field(default=None, description="The `next_cursor` of the page before; none for the first.")
    limit: int = Field(default=50, ge=1, le=200)


class CursorPage(BaseModel, Generic[T]):
    """One page of a list."""

    items: list[T]
    next_cursor: str | None = Field(description="Send it as `cursor` for the next page; null on the last one.")
