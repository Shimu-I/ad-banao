"""Emailed one-time links stored in one_time_codes (P3-14): issue, find, count, invalidate.

Callers commit. Only the SHA-256 of a token is stored; the token itself exists only in the email.
"""

from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db.models import OneTimeCode, User
from app.domain import one_time_codes as otc


def issue_link(db: Session, user: User, purpose: str, now: datetime) -> str:
    """Add a fresh link for the user and return its token (to put in the email)."""
    token = otc.new_link_token()
    db.add(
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
    db.execute(
        update(OneTimeCode)
        .where(OneTimeCode.user_id == user_id, OneTimeCode.purpose == purpose, OneTimeCode.used_at.is_(None))
        .values(used_at=now)
    )


def find_link(db: Session, token: str, purpose: str) -> OneTimeCode | None:
    """The link row for a token, or None."""
    return db.scalar(
        select(OneTimeCode).where(OneTimeCode.token_hash == otc.digest(token), OneTimeCode.purpose == purpose)
    )


def sends_in_last_day(
    db: Session, user_id: int, purpose: str, now: datetime
) -> tuple[int, datetime | None, datetime | None]:
    """How many links of this purpose were emailed in the last 24 hours, the first and the latest send time."""
    since = now - timedelta(seconds=otc.DAY_SECONDS)
    count, first, last = db.execute(
        select(func.count(OneTimeCode.id), func.min(OneTimeCode.created_at), func.max(OneTimeCode.created_at)).where(
            OneTimeCode.user_id == user_id, OneTimeCode.purpose == purpose, OneTimeCode.created_at > since
        )
    ).one()
    return int(count), first, last
