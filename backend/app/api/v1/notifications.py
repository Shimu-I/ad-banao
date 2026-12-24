"""The bell: a person's own notifications."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.v1.common import PathId
from app.api.v1.deps import get_current_user
from app.core.errors import NotFoundError
from app.db.models import Notification, User
from app.db.session import get_db
from app.schemas.notifications import NotificationList, NotificationRead

router = APIRouter(prefix="/notifications", tags=["notifications"])

SHOWN = 30


def as_read(n: Notification) -> NotificationRead:
    """The API shape of one notification."""
    return NotificationRead(
        id=n.id, title=n.title, body=n.body, kind=n.kind, created_at=n.created_at, read=n.read_at is not None
    )


@router.get("", response_model=NotificationList)
def my_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> NotificationList:
    """The newest notifications for the signed-in person, and the unread count."""
    unread = db.scalar(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
    )
    rows = db.scalars(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(SHOWN)
    )
    return NotificationList(unread=unread or 0, items=[as_read(n) for n in rows])


@router.post("/read-all", status_code=204)
def read_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    """Mark every notification read."""
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    db.commit()


@router.post("/{notification_id}/read", status_code=204)
def read_one(notification_id: PathId, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    """Mark one notification read. Someone else's is a 404."""
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != user.id:
        raise NotFoundError("Notification not found.")
    if n.read_at is None:
        n.read_at = datetime.now(UTC)
        db.commit()
