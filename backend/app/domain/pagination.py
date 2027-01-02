"""Cursor pages: a list is read from the row the last page ended on, not from a row count.

A row added or archived between two requests therefore never repeats or hides another one, which an offset would do.
The cursor is the id of that row, encoded so that clients pass it on instead of building one: what is inside may change.
"""

import re
from base64 import urlsafe_b64decode, urlsafe_b64encode
from collections.abc import Callable, Sequence
from typing import TypeVar

from app.domain.sentences import say

T = TypeVar("T")

_ID = re.compile(r"[1-9][0-9]{0,9}", re.ASCII)
MAX_CURSOR = 16
"""The longest cursor: the largest id has ten digits, which is fourteen characters encoded."""


def encode_cursor(row_id: int) -> str:
    """The cursor of the page that starts after this row."""
    return urlsafe_b64encode(str(row_id).encode()).decode().rstrip("=")


def decode_cursor(cursor: str) -> int:
    """The id a cursor stands for.

    Raises:
        ValueError: when the API did not make this cursor.
    """
    problem = say("form.wrong_cursor")
    if len(cursor) > MAX_CURSOR:
        raise ValueError(problem)
    try:
        text = urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode("ascii")
    except ValueError as error:
        raise ValueError(problem) from error
    if not _ID.fullmatch(text) or encode_cursor(int(text)) != cursor:
        raise ValueError(problem)
    return int(text)


def cut_page(rows: Sequence[T], limit: int, id_of: Callable[[T], int]) -> tuple[list[T], str | None]:
    """Split what a query for ``limit + 1`` rows found into the page and the cursor of the next one.

    Args:
        rows: Up to ``limit + 1`` rows in list order; the extra one only shows that there is more.
        limit: How many rows a page holds.
        id_of: Reads the id of a row.

    Returns:
        The rows of this page, and the next cursor or None on the last page.
    """
    page = list(rows[:limit])
    return page, encode_cursor(id_of(page[-1])) if len(rows) > limit else None
