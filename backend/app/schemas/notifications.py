"""Shapes for notifications."""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.pagination import CursorPage, CursorQuery
from app.schemas.types import DbId, UtcDateTime
from app.schemas.words import MessageWords


class NotificationRead(BaseModel):
    """One notification as the bell shows it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    body: str
    title_words: MessageWords | None  # empty for what an admin wrote
    body_words: MessageWords | None
    kind: str
    created_at: UtcDateTime
    read: bool


class NotificationListQuery(CursorQuery):
    """Which page of messages; the bell shows 30."""

    limit: int = Field(default=30, ge=1, le=200)


class NotificationList(CursorPage[NotificationRead]):
    """One page of notifications, newest first, and how many are unread in all."""

    unread: int


class NotificationSend(BaseModel):
    """An admin's message: to one user, or to everyone when user_id is left out."""

    user_id: DbId | None = None
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(default="", max_length=5000)


class NotificationSent(BaseModel):
    """How many people got it."""

    sent: int


class SentNotification(BaseModel):
    """One line of what admins sent: when, and to whom with the title."""

    at: UtcDateTime
    detail: str


class SentNotificationPage(CursorPage[SentNotification]):
    """One page of what admins sent, newest first."""
