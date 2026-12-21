"""Create notifications. The caller commits, so a notification is saved together with what caused it."""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Notification, User
from app.domain.roles import ROLE_ADMIN

KIND_MESSAGE = "message"  # written by an admin
KIND_SIGNUP = "signup"  # a new person joined (for admins)
KIND_REPORT = "report"  # a person reported a problem (for admins)


def notify(db: Session, user_ids: Iterable[int], title: str, body: str = "", kind: str = KIND_MESSAGE) -> int:
    """Add one notification for each user id; returns how many."""
    count = 0
    for user_id in user_ids:
        db.add(Notification(user_id=user_id, title=title[:160], body=body[:5000], kind=kind))
        count += 1
    return count


def active_user_ids(db: Session) -> list[int]:
    """Every active account."""
    return list(db.scalars(select(User.id).where(User.is_active.is_(True))))


def notify_admins(db: Session, title: str, body: str = "", kind: str = KIND_MESSAGE) -> int:
    """Tell every active admin."""
    ids = db.scalars(select(User.id).where(User.is_active.is_(True), User.role == ROLE_ADMIN))
    return notify(db, list(ids), title, body, kind)
