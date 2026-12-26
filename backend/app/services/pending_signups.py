"""Sign-ups that wait for their emailed code (pending_signups): start, find, resend, check, finish.

No account exists until the right code is typed. Each attempt is found by a random token that only the sign-up page
holds; the code is bound to that attempt, so someone who starts a sign-up with another person's address can neither
change that person's details nor use the code that was sent for that person's own attempt. Callers commit.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.db.models import PendingSignup
from app.domain import one_time_codes as otc
from app.repositories import PendingSignupRepository

# A pending sign-up is forgotten a day after it started, whatever happened to its codes.
KEEP_SECONDS = otc.DAY_SECONDS


@dataclass(frozen=True)
class Details:
    """What the sign-up form gave, ready to become an account (the password is already hashed)."""

    email: str
    password_hash: str
    display_name: str
    business_name: str | None


@dataclass(frozen=True)
class Issued:
    """A pending sign-up and the two secrets that exist only in this response and in the email."""

    row: PendingSignup
    token: str
    code: str


def _code_digest(token_hash: str, code: str) -> str:
    """The stored form of a code: it only matches inside the sign-up attempt it was sent for."""
    return otc.digest(f"{token_hash}:{code}")


def forget_old(db: Session, now: datetime) -> None:
    """Delete pending sign-ups older than a day."""
    PendingSignupRepository(db).delete_started_before(now - timedelta(seconds=KEEP_SECONDS))


def wait_seconds(db: Session, email: str, now: datetime) -> int:
    """Seconds before another code may be emailed to this address: one a minute, five a day. 0 = send now."""
    since = now - timedelta(seconds=otc.DAY_SECONDS)
    sends, first, last = PendingSignupRepository(db).sends_since(email, since)
    return otc.resend_wait_seconds(last_sent_at=last, sent_today=sends, now=now, first_sent_today_at=first)


def start(db: Session, details: Details, now: datetime) -> Issued:
    """Add a pending sign-up with a fresh token and code."""
    token = otc.new_link_token()
    code = otc.new_code()
    token_hash = otc.digest(token)
    row = PendingSignup(
        token_hash=token_hash,
        email=details.email,
        password_hash=details.password_hash,
        display_name=details.display_name,
        business_name=details.business_name,
        code_hash=_code_digest(token_hash, code),
        code_expires_at=now + timedelta(minutes=otc.CODE_MINUTES),
        code_sent_at=now,
        attempts=0,
        sends=1,
        created_at=now,
    )
    PendingSignupRepository(db).add(row)
    return Issued(row, token, code)


def details(row: PendingSignup) -> Details:
    """The form details a pending sign-up holds."""
    return Details(row.email, row.password_hash, row.display_name, row.business_name)


def find(db: Session, token: str, now: datetime) -> PendingSignup | None:
    """The pending sign-up for a token, or None when there is none or it is older than a day."""
    row = PendingSignupRepository(db).by_digest(otc.digest(token))
    if row is None or otc._aware(row.created_at) < now - timedelta(seconds=KEEP_SECONDS):
        return None
    return row


def new_code(row: PendingSignup, now: datetime) -> str:
    """Replace the attempt's code with a fresh one (the old one stops working) and count the send."""
    code = otc.new_code()
    row.code_hash = _code_digest(row.token_hash, code)
    row.code_expires_at = now + timedelta(minutes=otc.CODE_MINUTES)
    row.code_sent_at = now
    row.attempts = 0
    row.sends += 1
    return code


def check(row: PendingSignup, code: str, now: datetime) -> otc.CodeCheck:
    """Check a typed code against the attempt, with the same rules as every emailed code (10 minutes, 5 tries)."""
    return otc.check_code(
        f"{row.token_hash}:{code}", row.code_hash, expires_at=row.code_expires_at, attempts=row.attempts, now=now
    )


def finish(db: Session, email: str) -> None:
    """The account exists now: forget every pending sign-up for this address."""
    PendingSignupRepository(db).delete_for_email(email)


def forget(db: Session, token: str) -> None:
    """Remove one attempt, because its code could not be emailed."""
    attempts = PendingSignupRepository(db)
    row = attempts.by_digest(otc.digest(token))
    if row is not None:
        attempts.delete(row)
