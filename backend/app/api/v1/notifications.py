"""The bell: a person's own notifications."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.api.v1.common import PathId
from app.api.v1.deps import get_current_user
from app.core.errors import NotFoundError
from app.db.models import Notification, User
from app.db.session import get_db
from app.schemas.notifications import NotificationList, NotificationListQuery
from app.services.notifications import page_of

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", operation_id="list_notifications", response_model=NotificationList)
def my_notifications(
    query: Annotated[NotificationListQuery, Query()],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationList:
    """One page of the signed-in person's notifications, newest first, and the unread count."""
    return page_of(db, user.id, query)


@router.post("/read-all", operation_id="mark_all_notifications_read", status_code=204)
def read_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    """Mark every notification read."""
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    db.commit()


@router.post("/{notification_id}/read", operation_id="mark_notification_read", status_code=204)
def read_one(notification_id: PathId, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    """Mark one notification read. Someone else's is a 404."""
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != user.id:
        raise NotFoundError("Notification not found.")
    if n.read_at is None:
        n.read_at = datetime.now(UTC)
        db.commit()
