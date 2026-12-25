"""Emailed one-time links and typed codes stored in one_time_codes: issue, find, check, count, invalidate.

Callers commit. Only the SHA-256 of a token is stored; the token itself exists only in the email.
"""

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.db.models import OneTimeCode, User
from app.domain import one_time_codes as otc
from app.repositories import OneTimeCodeRepository


def issue_link(db: Session, user: User, purpose: str, now: datetime, code: str | None = None) -> str:
    """Add a fresh link for the user, with the typed code of the same email, and return its token."""
    token = otc.new_link_token()
    OneTimeCodeRepository(db).add(
        OneTimeCode(
            user_id=user.id,
            purpose=purpose,
            token_hash=otc.digest(token),
            code_hash=_code_digest(user.id, code) if code else None,
            expires_at=otc.link_expiry(now),
            sent_at=now,
        )
    )
    return token


def _code_digest(user_id: int, code: str) -> str:
    """The stored form of a typed code: the account is part of it, so a code only works where it was sent."""
    return otc.digest(f"{user_id}:{code}")


def check_code(db: Session, user_id: int, code: str, now: datetime) -> tuple[otc.CodeCheck, int]:
    """Check a typed code against the newest email and count a wrong try. Also returns the wrong tries before it."""
    row = OneTimeCodeRepository(db).newest_open(user_id, otc.EMAIL_VERIFY)
    if row is None:
        return otc.CodeCheck(otc.CodeStatus.EXPIRED, 0), 0
    before = row.attempts
    result = otc.check_code(
        f"{user_id}:{code}", row.code_hash, expires_at=otc.code_expiry(row.sent_at), attempts=before, now=now
    )
    row.attempts = result.attempts
    return result, before


def invalidate_open_links(db: Session, user_id: int, purpose: str, now: datetime) -> None:
    """Mark every unused link of this purpose as used, so only the newest one works."""
    OneTimeCodeRepository(db).close_open(user_id, purpose, now)


def find_valid_link(db: Session, token: str, purpose: str, now: datetime) -> OneTimeCode | None:
    """The link row for a token that still works, or None when it is unknown, used or expired."""
    row = OneTimeCodeRepository(db).by_digest(otc.digest(token), purpose)
    if row is None:
        return None
    status = otc.link_status(expires_at=row.expires_at, used_at=row.consumed_at, now=now)
    return row if status is otc.CodeStatus.VALID else None


def sends_in_last_day(
    db: Session, user_id: int, purpose: str, now: datetime
) -> tuple[int, datetime | None, datetime | None]:
    """How many links of this purpose were emailed in the last 24 hours, the first and the latest send time."""
    since = now - timedelta(seconds=otc.DAY_SECONDS)
    return OneTimeCodeRepository(db).sends_since(user_id, purpose, since)
