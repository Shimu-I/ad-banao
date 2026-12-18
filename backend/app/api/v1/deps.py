"""Shared request dependencies."""

from datetime import UTC, datetime

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import User, UserSession
from app.db.session import get_db
from app.domain.email_policy import EmailPolicy
from app.domain.roles import ROLE_ADMIN
from app.domain.security import hash_token
from app.services.email_policy import build_email_policy

SESSION_COOKIE = "adbanao_session"


def get_current_session(
    token: str | None = Cookie(default=None, alias=SESSION_COOKIE),
    db: Session = Depends(get_db),
) -> UserSession:
    """Return the session for the cookie, or raise 401 (missing, unknown, expired) or 403 (suspended)."""
    if not token:
        raise HTTPException(status_code=401, detail="Not signed in")
    row = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
    if row is None:
        raise HTTPException(status_code=401, detail="Not signed in")
    expires = row.expires_at
    if expires.tzinfo is None:  # SQLite returns naive datetimes
        expires = expires.replace(tzinfo=UTC)
    if expires <= datetime.now(UTC):
        db.delete(row)
        db.commit()
        raise HTTPException(status_code=401, detail="Session expired. Sign in again.")
    if not row.user.is_active:
        raise HTTPException(status_code=403, detail="This account has been suspended.")
    return row


def get_current_user(session: UserSession = Depends(get_current_session)) -> User:
    """Return the signed-in user."""
    return session.user


ADMIN_VERIFY_DETAIL = "Admin sign-in required."


def require_admin(session: UserSession = Depends(get_current_session)) -> User:
    """Only active admins who signed in on the admin page (email, password and secret word).

    Signed out: 401. Not an admin: 403 "Admins only." An admin who signed in on the normal
    page: 403 "Admin sign-in required." so the page can send them to the admin sign-in.
    """
    user = session.user
    if user.role != ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="Admins only.")
    if not session.admin_verified:
        raise HTTPException(status_code=403, detail=ADMIN_VERIFY_DETAIL)
    return user


def get_verified_user(user: User = Depends(get_current_user)) -> User:
    """The signed-in user, but only once their email is confirmed (when email is set up on the server)."""
    if user.needs_email_verification:
        raise HTTPException(status_code=403, detail="Confirm your email first. We sent you a 6-digit code.")
    return user


def get_email_policy() -> EmailPolicy:
    """The sign-up email rules for this deployment (tests override it to use a fake resolver)."""
    return build_email_policy(get_settings())
