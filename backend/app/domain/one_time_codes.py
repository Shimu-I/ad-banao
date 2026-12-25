"""Emailed one-time codes and links: email confirmation and password reset (P3-14).

Pure rules. A code is 6 digits that the person types (10 minutes, 5 wrong tries); a link carries a long random
token (30 minutes, single use). Only SHA-256 digests are stored, so a database leak reveals no working code or link.
"""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

CODE_MINUTES = 10
LINK_MINUTES = 30
MAX_ATTEMPTS = 5
RESEND_SECONDS = 60
DAILY_SENDS = 5
DAY_SECONDS = 86_400

EMAIL_VERIFY = "email_verify"
RESET_LINK = "password_reset"
PURPOSES = (EMAIL_VERIFY, RESET_LINK)


class CodeStatus(StrEnum):
    """Where a code or link stands."""

    VALID = "valid"
    WRONG = "wrong"
    EXPIRED = "expired"
    LOCKED = "locked"
    USED = "used"


@dataclass(frozen=True)
class CodeCheck:
    """The result of one typed code: accepted, and the attempt count to store."""

    status: CodeStatus
    attempts: int
    invalidate: bool = False

    @property
    def accepted(self) -> bool:
        """True only for the right code, in time, before the lock."""
        return self.status is CodeStatus.VALID


def new_code() -> str:
    """Six random digits, leading zeros kept."""
    return f"{secrets.randbelow(1_000_000):06d}"


def new_link_token() -> str:
    """A URL-safe token with 256 bits of randomness."""
    return secrets.token_urlsafe(32)


def digest(secret: str) -> str:
    """The SHA-256 hex digest, the only form of a code or token that is stored."""
    return hashlib.sha256(secret.encode()).hexdigest()


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)  # SQLite returns naive datetimes


def check_code(
    given: str, stored_digest: str | None, *, expires_at: datetime | None, attempts: int, now: datetime
) -> CodeCheck:
    """Check a typed code. The fifth wrong try locks it, after which even the right code is refused."""
    if not stored_digest or expires_at is None or _aware(expires_at) < now:
        return CodeCheck(CodeStatus.EXPIRED, attempts)
    if attempts >= MAX_ATTEMPTS:
        return CodeCheck(CodeStatus.LOCKED, attempts, invalidate=True)
    if hmac.compare_digest(stored_digest, digest(given)):
        return CodeCheck(CodeStatus.VALID, attempts)
    attempts += 1
    if attempts >= MAX_ATTEMPTS:
        return CodeCheck(CodeStatus.LOCKED, attempts, invalidate=True)
    return CodeCheck(CodeStatus.WRONG, attempts)


def link_status(*, expires_at: datetime, used_at: datetime | None, now: datetime) -> CodeStatus:
    """A link works once, until it expires."""
    if used_at is not None:
        return CodeStatus.USED
    if _aware(expires_at) < now:
        return CodeStatus.EXPIRED
    return CodeStatus.VALID


def code_expiry(sent_at: datetime) -> datetime:
    """When the code of an email sent then stops working; its link lasts longer."""
    return sent_at + timedelta(minutes=CODE_MINUTES)


def link_expiry(now: datetime) -> datetime:
    """When a link made now stops working."""
    return now + timedelta(minutes=LINK_MINUTES)


def resend_wait_seconds(
    *, last_sent_at: datetime | None, sent_today: int, now: datetime, first_sent_today_at: datetime | None = None
) -> int:
    """Seconds before another email may be sent: one a minute, five in 24 hours. 0 = send now."""
    if sent_today >= DAILY_SENDS:
        if first_sent_today_at is None:
            return DAY_SECONDS
        return max(1, int(DAY_SECONDS - (now - _aware(first_sent_today_at)).total_seconds()) + 1)
    if last_sent_at is None:
        return 0
    elapsed = (now - _aware(last_sent_at)).total_seconds()
    return max(0, int(RESEND_SECONDS - elapsed + 0.999)) if elapsed < RESEND_SECONDS else 0
