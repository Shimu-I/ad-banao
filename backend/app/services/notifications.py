"""Notifications: creating them for others, and NotificationService for the person who reads them.

`notify` and `notify_admins` work in the caller's transaction, so a notification is saved together with what caused it.
"""

from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.models import Notification
from app.domain.catalog import Role
from app.domain.pagination import cut_page
from app.domain.sentences import say, words_of
from app.repositories import NotificationRepository, UserRepository
from app.schemas.notifications import NotificationList, NotificationListQuery, NotificationRead
from app.schemas.words import MessageWords
from app.services.uow import UnitOfWork

KIND_MESSAGE = "message"  # written by an admin
KIND_SIGNUP = "signup"  # a new person joined (for admins)
KIND_REPORT = "report"  # a person reported a problem (for admins)


def notify(db: Session, user_ids: Iterable[int], title: str, body: str = "", kind: str = KIND_MESSAGE) -> int:
    """Add one notification for each user id; returns how many."""
    count = 0
    for user_id in user_ids:
        db.add(
            Notification(
                user_id=user_id,
                title=title[:160],
                body=body[:5000],
                title_words=words_of(title),
                body_words=words_of(body),
                kind=kind,
            )
        )
        count += 1
    return count


def notify_admins(db: Session, title: str, body: str = "", kind: str = KIND_MESSAGE) -> int:
    """Tell every active admin."""
    return notify(db, UserRepository(db).active_ids(Role.ADMIN), title, body, kind)


def _words(stored: dict[str, Any] | None) -> MessageWords | None:
    return MessageWords.model_validate(stored) if stored else None


class NotificationService:
    """The bell for one request: a person's own notifications.

    Args:
        units: Opens a unit of work (one transaction).
    """

    def __init__(self, units: Callable[[], UnitOfWork]) -> None:
        """Keep the unit of work factory."""
        self._units = units

    def page(self, user_id: int, query: NotificationListQuery) -> NotificationList:
        """One page of this person's notifications, newest first, and how many are unread in all."""
        with self._units() as uow:
            repository = NotificationRepository(uow.session)
            found = repository.newest(user_id, before=query.cursor, limit=query.limit + 1)
            notes, next_cursor = cut_page(found, query.limit, lambda note: note.id)
            items = [
                NotificationRead(
                    id=n.id,
                    title=n.title,
                    body=n.body,
                    title_words=_words(n.title_words),
                    body_words=_words(n.body_words),
                    kind=n.kind,
                    created_at=n.created_at,
                    read=n.read_at is not None,
                )
                for n in notes
            ]
            return NotificationList(items=items, next_cursor=next_cursor, unread=repository.count_unread(user_id))

    def mark_all_read(self, user_id: int) -> None:
        """Mark every notification of this person read."""
        with self._units() as uow:
            NotificationRepository(uow.session).mark_all_read(user_id, datetime.now(UTC))
            uow.commit()

    def mark_read(self, user_id: int, notification_id: int) -> None:
        """Mark one notification read; one that was read before keeps its first time.

        Raises:
            NotFoundError: There is none, or it belongs to someone else.
        """
        with self._units() as uow:
            note = NotificationRepository(uow.session).get(notification_id)
            if note is None or note.user_id != user_id:
                raise NotFoundError(say("missing.notification"))
            if note.read_at is None:
                note.read_at = datetime.now(UTC)
                uow.commit()
