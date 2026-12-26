"""Creates or updates the first admin from private settings, so no admin password lives in the code.

Set ADMIN_BOOTSTRAP_EMAIL, ADMIN_BOOTSTRAP_PASSWORD and ADMIN_BOOTSTRAP_SECRET_WORD on the host (for example
in the Render dashboard). It runs when the API starts and is safe to repeat: the account is made an admin
and its password and secret word are set to the current settings. To change them, change the settings and
restart. Remove the settings and the account keeps working with the last values.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import activity
from app.db.models import User
from app.domain import events
from app.domain.catalog import Language, Role
from app.domain.events import DomainEvent
from app.domain.security import PASSWORD_MIN, hash_password


def ensure_admin(db: Session, email: str, password: str, secret_word: str) -> str:
    """Returns "created", "updated" or "skipped" (when a setting is missing or too short)."""
    email, secret_word = email.strip().lower(), secret_word.strip()
    if not email or len(password) < PASSWORD_MIN or len(secret_word) < PASSWORD_MIN:
        return "skipped"
    user = db.scalar(select(User).where(User.email == email))
    state = "updated"
    if user is None:
        user = User(
            email=email,
            display_name="Admin",
            language=Language.EN,
            password_hash=hash_password(password),
            email_verified_at=datetime.now(UTC),
        )  # set by the site owner, so trusted
        db.add(user)
        state = "created"
    user.role = Role.ADMIN
    user.is_active = True
    user.password_hash = hash_password(password)
    user.admin_secret_hash = hash_password(secret_word)
    db.flush()
    activity.record(db, DomainEvent(events.ADMIN_ROLE_CHANGED, user.id, f"admin {state} from server settings"))
    db.commit()
    return state
