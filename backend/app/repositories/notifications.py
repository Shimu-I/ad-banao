"""A person's own notifications."""

from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db.models import Notification
from app.repositories.base import Repository


class NotificationRepository(Repository[Notification]):
    """The messages shown under the bell."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, Notification)

    def newest(self, user_id: int, *, before: int | None, limit: int) -> list[Notification]:
        """This person's notifications, newest first, only those older than `before` when given."""
        stmt = select(Notification).where(Notification.user_id == user_id)
        if before is not None:
            stmt = stmt.where(Notification.id < before)
        return list(self.session.scalars(stmt.order_by(Notification.id.desc()).limit(limit)))

    def count_unread(self, user_id: int) -> int:
        """How many this person has not read."""
        stmt = select(func.count()).select_from(Notification)
        return self.session.scalar(stmt.where(Notification.user_id == user_id, Notification.read_at.is_(None))) or 0

    def mark_all_read(self, user_id: int, now: datetime) -> None:
        """Mark every unread notification of this person read."""
        unread = update(Notification).where(Notification.user_id == user_id, Notification.read_at.is_(None))
        self.session.execute(unread.values(read_at=now))
