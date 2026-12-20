"""Shapes for notifications."""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.types import DbId, UtcDateTime


class NotificationRead(BaseModel):
    """One notification as the bell shows it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    body: str
    kind: str
    created_at: UtcDateTime
    read: bool


class NotificationList(BaseModel):
    """The newest notifications and how many are unread."""

    unread: int
    items: list[NotificationRead]


class NotificationSend(BaseModel):
    """An admin's message: to one user, or to everyone when user_id is left out."""

    user_id: DbId | None = None
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(default="", max_length=1000)


class NotificationSent(BaseModel):
    """How many people got it."""

    sent: int


class SentNotification(BaseModel):
    """One line of what admins sent: when, and to whom with the title."""

    at: UtcDateTime
    detail: str
