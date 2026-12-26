"""How an account looks to its owner, and whether its email still has to be confirmed."""

from app.core.config import Settings
from app.db.models import User
from app.schemas.auth import UserRead


def needs_email_verification(settings: Settings, user: User) -> bool:
    """True only when email is set up on this server and the address has not been confirmed."""
    return settings.email_enabled and user.email_verified_at is None


def read_account(settings: Settings, user: User) -> UserRead:
    """The account as the API returns it."""
    return UserRead(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        business_name=user.business_name,
        phone=user.phone,
        language=user.language,
        role=user.role,
        has_avatar=user.has_avatar,
        needs_email_verification=needs_email_verification(settings, user),
        created_at=user.created_at,
    )
