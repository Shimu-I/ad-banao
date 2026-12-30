"""The bell: a person's own notifications."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.v1.common import PathId
from app.api.v1.deps import Notifications, SignedIn
from app.db.models import User
from app.schemas.notifications import NotificationList, NotificationListQuery

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", operation_id="list_notifications", response_model=NotificationList)
def my_notifications(
    query: Annotated[NotificationListQuery, Query()], notifications: Notifications, user: User = SignedIn
) -> NotificationList:
    """One page of the signed-in person's notifications, newest first, and the unread count."""
    return notifications.page(user.id, query)


@router.post("/read-all", operation_id="mark_all_notifications_read", status_code=204)
def read_all(notifications: Notifications, user: User = SignedIn) -> None:
    """Mark every notification read."""
    notifications.mark_all_read(user.id)


@router.post("/{notification_id}/read", operation_id="mark_notification_read", status_code=204)
def read_one(notification_id: PathId, notifications: Notifications, user: User = SignedIn) -> None:
    """Mark one notification read. Someone else's is a 404."""
    notifications.mark_read(user.id, notification_id)
