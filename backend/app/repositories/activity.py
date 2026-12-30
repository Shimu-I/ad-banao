"""Reads of the audit log for the admin pages."""

from dataclasses import dataclass

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.db.models import AuditEvent, User
from app.domain import events
from app.domain.admin_stats import Span
from app.repositories.base import Repository


@dataclass(frozen=True)
class EventFilter:
    """Which activity lines to read; None (or an unknown group) does not filter."""

    span: Span | None = None
    group: str | None = None
    event_type: str | None = None
    user_id: int | None = None


class ActivityRepository(Repository[AuditEvent]):
    """The audit log, newest first, each line with the account it concerns and the admin who did it."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, AuditEvent)

    def count(self, wanted: EventFilter) -> int:
        """How many lines match."""
        return self.session.scalar(select(func.count()).select_from(_filtered(wanted).subquery())) or 0

    def newest(self, wanted: EventFilter, *, limit: int, offset: int = 0) -> list[AuditEvent]:
        """One slice of the matching lines."""
        stmt = (
            _filtered(wanted)
            .options(joinedload(AuditEvent.actor), joinedload(AuditEvent.subject_user))
            .order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc())
        )
        return list(self.session.scalars(stmt.limit(limit).offset(offset)))

    def sent_messages(self, *, before: int | None, limit: int) -> list[AuditEvent]:
        """The messages admins sent, newest first, only those older than `before` when given."""
        stmt = (
            select(AuditEvent)
            .where(AuditEvent.action == events.ADMIN_NOTIFIED)
            .order_by(AuditEvent.id.desc())
            .limit(limit)
        )
        if before is not None:
            stmt = stmt.where(AuditEvent.id < before)
        return list(self.session.scalars(stmt))


def _filtered(wanted: EventFilter) -> Select[AuditEvent]:
    stmt = select(AuditEvent)
    if wanted.span is not None:
        stmt = stmt.where(AuditEvent.occurred_at >= wanted.span.start, AuditEvent.occurred_at < wanted.span.end)
    if wanted.event_type:
        stmt = stmt.where(AuditEvent.action == wanted.event_type)
    elif wanted.group in events.GROUPS:
        stmt = stmt.where(AuditEvent.action.in_(events.GROUPS[wanted.group]))
    if wanted.user_id is not None:
        # Both what the person did and what an admin did to them, or what they did as an admin.
        person = select(User.public_id).where(User.id == wanted.user_id).scalar_subquery()
        stmt = stmt.where(or_(AuditEvent.actor_user_id == wanted.user_id, AuditEvent.subject_public_id == person))
    return stmt
