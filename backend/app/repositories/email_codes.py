"""Emailed one-time links and the sign-ups that wait for their code. Rows hold digests only, never a secret."""

from datetime import datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.db.models import OneTimeCode, PendingSignup
from app.repositories.base import Repository

SendTimes = tuple[int, datetime | None, datetime | None]
"""How many emails were sent, with the first and the latest time."""


class OneTimeCodeRepository(Repository[OneTimeCode]):
    """Emails with a link and maybe a code (one_time_codes)."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, OneTimeCode)

    def by_digest(self, token_digest: str, purpose: str) -> OneTimeCode | None:
        """The link with this token digest and purpose, or None."""
        return self.session.scalar(
            select(OneTimeCode).where(OneTimeCode.token_hash == token_digest, OneTimeCode.purpose == purpose)
        )

    def newest_open(self, user_id: int, purpose: str) -> OneTimeCode | None:
        """The last email of this purpose, unless it was used already; only its code counts."""
        stmt = select(OneTimeCode).where(OneTimeCode.user_id == user_id, OneTimeCode.purpose == purpose)
        row = self.session.scalar(stmt.order_by(OneTimeCode.sent_at.desc(), OneTimeCode.id.desc()).limit(1))
        return row if row is not None and row.consumed_at is None else None

    def close_open(self, user_id: int, purpose: str, now: datetime) -> None:
        """Mark every unused link of this purpose as used."""
        self.session.execute(
            update(OneTimeCode)
            .where(OneTimeCode.user_id == user_id, OneTimeCode.purpose == purpose, OneTimeCode.consumed_at.is_(None))
            .values(consumed_at=now)
        )

    def sends_since(self, user_id: int, purpose: str, since: datetime) -> SendTimes:
        """The links of this purpose emailed to an account after a moment."""
        sent = OneTimeCode.sent_at
        count, first, last = self.session.execute(
            select(func.count(OneTimeCode.id), func.min(sent), func.max(sent)).where(
                OneTimeCode.user_id == user_id, OneTimeCode.purpose == purpose, sent > since
            )
        ).one()
        return int(count), first, last


class PendingSignupRepository(Repository[PendingSignup]):
    """Sign-up attempts without an account yet (pending_signups)."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, PendingSignup)

    def by_digest(self, token_digest: str) -> PendingSignup | None:
        """The attempt with this token digest, or None."""
        return self.session.scalar(select(PendingSignup).where(PendingSignup.token_hash == token_digest))

    def delete_started_before(self, moment: datetime) -> None:
        """Forget the attempts that started before a moment."""
        self.session.execute(delete(PendingSignup).where(PendingSignup.created_at < moment))

    def delete_for_email(self, email: str) -> None:
        """Forget every attempt for an address."""
        self.session.execute(delete(PendingSignup).where(PendingSignup.email == email))

    def sends_since(self, email: str, since: datetime) -> SendTimes:
        """The codes emailed to an address by attempts that started after a moment."""
        sends, first, last = self.session.execute(
            select(
                func.coalesce(func.sum(PendingSignup.sends), 0),
                func.min(PendingSignup.created_at),
                func.max(PendingSignup.code_sent_at),
            ).where(PendingSignup.email == email, PendingSignup.created_at > since)
        ).one()
        return int(sends), first, last
