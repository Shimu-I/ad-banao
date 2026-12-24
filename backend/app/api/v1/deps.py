"""Shared request dependencies.

Per-app resources (settings, file storage, AI providers) come from `request.app.state`, where the app factory put
them; nothing here reads a module-level singleton.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import User, UserSession
from app.db.session import get_db
from app.domain.email_policy import EmailPolicy
from app.domain.generation import Provider
from app.domain.roles import ROLE_ADMIN
from app.domain.security import hash_token
from app.services.email_policy import build_email_policy
from app.storage import Storage

SESSION_COOKIE = "adbanao_session"


def get_app_settings(request: Request) -> Settings:
    """The settings of the app serving this request."""
    settings: Settings = request.app.state.settings
    return settings


def get_storage(request: Request) -> Storage:
    """Where this app keeps uploaded files."""
    storage: Storage = request.app.state.resources.storage
    return storage


def get_ai_providers(request: Request) -> list[Provider]:
    """The text AI providers this app tries, in order; empty when no key is set."""
    providers: list[Provider] = request.app.state.resources.providers
    return providers


RequestSettings = Annotated[Settings, Depends(get_app_settings)]
FileStorage = Annotated[Storage, Depends(get_storage)]
AiProviders = Annotated[list[Provider], Depends(get_ai_providers)]


@dataclass(frozen=True)
class RouteResources:
    """Settings, storage and AI providers in one argument, for routes that need more than one of them."""

    settings: Settings
    storage: Storage
    providers: list[Provider]


def get_route_resources(settings: RequestSettings, storage: FileStorage, providers: AiProviders) -> RouteResources:
    """Gather the per-app resources; built from the single dependencies, so overriding one of them still applies."""
    return RouteResources(settings=settings, storage=storage, providers=providers)


Resources = Annotated[RouteResources, Depends(get_route_resources)]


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


def get_email_policy(settings: RequestSettings) -> EmailPolicy:
    """The sign-up email rules for this deployment (tests override it to use a fake resolver)."""
    return build_email_policy(settings)
