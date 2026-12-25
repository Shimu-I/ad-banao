"""Emailed one-time links stored in one_time_codes (P3-14): issue, find, count, invalidate.

Callers commit. Only the SHA-256 of a token is stored; the token itself exists only in the email.
"""

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.db.models import OneTimeCode, User
from app.domain import one_time_codes as otc
from app.repositories import OneTimeCodeRepository


def issue_link(db: Session, user: User, purpose: str, now: datetime) -> str:
    """Add a fresh link for the user and return its token (to put in the email)."""
    token = otc.new_link_token()
    OneTimeCodeRepository(db).add(
        OneTimeCode(
            user_id=user.id,
            purpose=purpose,
            token_hash=otc.digest(token),
            expires_at=otc.link_expiry(now),
            created_at=now,
        )
    )
    return token


def invalidate_open_links(db: Session, user_id: int, purpose: str, now: datetime) -> None:
    """Mark every unused link of this purpose as used, so only the newest one works."""
    OneTimeCodeRepository(db).close_open(user_id, purpose, now)


def find_valid_link(db: Session, token: str, purpose: str, now: datetime) -> OneTimeCode | None:
    """The link row for a token that still works, or None when it is unknown, used or expired."""
    row = OneTimeCodeRepository(db).by_digest(otc.digest(token), purpose)
    if row is None:
        return None
    status = otc.link_status(expires_at=row.expires_at, used_at=row.used_at, now=now)
    return row if status is otc.CodeStatus.VALID else None


def sends_in_last_day(
    db: Session, user_id: int, purpose: str, now: datetime
) -> tuple[int, datetime | None, datetime | None]:
    """How many links of this purpose were emailed in the last 24 hours, the first and the latest send time."""
    since = now - timedelta(seconds=otc.DAY_SECONDS)
    return OneTimeCodeRepository(db).sends_since(user_id, purpose, since)
