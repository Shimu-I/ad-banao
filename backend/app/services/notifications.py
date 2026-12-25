"""Create and list notifications. The caller commits, so a notification is saved together with what caused it."""

from collections.abc import Iterable

from sqlalchemy.orm import Session

from app.db.models import Notification
from app.domain.catalog import Role
from app.domain.pagination import cut_page
from app.repositories import NotificationRepository, UserRepository
from app.schemas.notifications import NotificationList, NotificationListQuery, NotificationRead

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


def notify_admins(db: Session, title: str, body: str = "", kind: str = KIND_MESSAGE) -> int:
    """Tell every active admin."""
    return notify(db, UserRepository(db).active_ids(Role.ADMIN), title, body, kind)


def page_of(db: Session, user_id: int, query: NotificationListQuery) -> NotificationList:
    """One page of this person's notifications, newest first, and how many are unread in all."""
    repository = NotificationRepository(db)
    found = repository.newest(user_id, before=query.cursor, limit=query.limit + 1)
    notes, next_cursor = cut_page(found, query.limit, lambda note: note.id)
    items = [
        NotificationRead(
            id=n.id, title=n.title, body=n.body, kind=n.kind, created_at=n.created_at, read=n.read_at is not None
        )
        for n in notes
    ]
    return NotificationList(items=items, next_cursor=next_cursor, unread=repository.count_unread(user_id))
