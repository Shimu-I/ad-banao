"""Field types shared by the request and response models."""

from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, Field


def as_utc(moment: datetime) -> datetime:
    """Return the same instant in UTC, reading a time without a zone as UTC.

    SQLite gives back times without a zone even for `DateTime(timezone=True)` columns, and the app
    stores every time in UTC, so a zone-less value is UTC.

    Args:
        moment: A time read from the database or built by the app.

    Returns:
        The instant with a UTC zone, which the API sends as an RFC 3339 `date-time` ending in "Z".
    """
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


UtcDateTime = Annotated[datetime, AfterValidator(as_utc)]
"""A time that the API always sends in UTC with its zone (REG-009)."""


MAX_ID = 2_147_483_647
"""The largest id or row offset the API accepts: ids are 32-bit INTEGER columns in PostgreSQL, and a bigger number
makes the database fail instead of finding nothing (REG-014)."""

DbId = Annotated[int, Field(ge=1, le=MAX_ID)]
"""An id sent in a request body."""
