"""Accounts and their sign-in sessions."""

from collections.abc import Iterable

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, joinedload

from app.db.models import User, UserSession
from app.domain.catalog import Role
from app.repositories.base import Repository


class UserRepository(Repository[User]):
    """Accounts, looked up by id or by their (lower-case) email address."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, User)

    def by_email(self, email: str) -> User | None:
        """The account with this email (already normalised by the caller), or None."""
        return self.session.scalar(select(User).where(User.email == email))

    def by_ids(self, user_ids: Iterable[int]) -> dict[int, User]:
        """The accounts with these ids, by id, in one statement; missing ones are left out."""
        return {user.id: user for user in self.session.scalars(select(User).where(User.id.in_(list(user_ids))))}

    def active_ids(self, role: Role | None = None) -> list[int]:
        """Every active account's id, only those with a role when one is given."""
        stmt = select(User.id).where(User.is_active.is_(True))
        if role is not None:
            stmt = stmt.where(User.role == role)
        return list(self.session.scalars(stmt))

    def count_active_admins(self) -> int:
        """How many admins can sign in now."""
        stmt = select(func.count(User.id)).where(User.role == Role.ADMIN, User.is_active.is_(True))
        return self.session.scalar(stmt) or 0


class SessionRepository(Repository[UserSession]):
    """Sign-in sessions, found by the hash of the cookie token."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, UserSession)

    def by_token_hash(self, token_hash: str) -> UserSession | None:
        """The session with this token hash and its account, in one query; None when there is none."""
        stmt = select(UserSession).options(joinedload(UserSession.user)).where(UserSession.token_hash == token_hash)
        return self.session.scalar(stmt)

    def end_by_token_hash(self, token_hash: str) -> None:
        """Delete the session with this token hash, if there is one."""
        self.session.execute(delete(UserSession).where(UserSession.token_hash == token_hash))

    def end_for_user(self, user_id: int, *, keep_id: int | None = None) -> None:
        """Delete every session of an account, except the one to keep."""
        stmt = delete(UserSession).where(UserSession.user_id == user_id)
        if keep_id is not None:
            stmt = stmt.where(UserSession.id != keep_id)
        self.session.execute(stmt)

    def drop_admin_access(self, user_id: int) -> None:
        """Leave the account signed in, but no longer through the admin page."""
        self.session.execute(update(UserSession).where(UserSession.user_id == user_id).values(admin_verified=False))
