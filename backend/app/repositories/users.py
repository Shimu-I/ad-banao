"""Accounts and their sign-in sessions."""

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import User, UserSession
from app.repositories.base import Repository


class UserRepository(Repository[User]):
    """Accounts, looked up by id or by their (lower-case) email address."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, User)

    def by_email(self, email: str) -> User | None:
        """The account with this email (already normalised by the caller), or None."""
        return self.session.scalar(select(User).where(User.email == email))


class SessionRepository(Repository[UserSession]):
    """Sign-in sessions, found by the hash of the cookie token."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, UserSession)

    def by_token_hash(self, token_hash: str) -> UserSession | None:
        """The session with this token hash and its account, in one query; None when there is none."""
        stmt = select(UserSession).options(joinedload(UserSession.user)).where(UserSession.token_hash == token_hash)
        return self.session.scalar(stmt)
