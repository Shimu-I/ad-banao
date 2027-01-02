"""Write one event to the audit log, and to ad_events when it is about an ad.

The caller commits. A script commits it together with the change; the app after the change (services/activity_log.py).
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.request_context import request_id_var
from app.db.conventions import utcnow
from app.db.models import AdEvent, AuditEvent, User
from app.domain.events import BY_ADMIN, DomainEvent, SubjectType, clean_detail


def record(db: Session, event: DomainEvent, *, occurred_at: datetime | None = None) -> None:
    """Add the lines of one event to the session.

    Args:
        db: The session; the caller commits.
        event: What happened.
        occurred_at: When, if not now.
    """
    moment, detail = occurred_at or utcnow(), clean_detail(event.detail)
    actor_id = event.actor_id if event.name in BY_ADMIN else event.user_id
    subject_type, public_id = (event.subject.type, event.subject.public_id) if event.subject else (None, None)
    if event.subject is None and event.user_id is not None:
        public_id = db.scalar(select(User.public_id).where(User.id == event.user_id))
        subject_type = SubjectType.USER if public_id else None
    request_id = request_id_var.get()
    db.add(
        AuditEvent(
            occurred_at=moment,
            actor_user_id=actor_id,
            workspace_id=event.workspace_id,
            subject_type=subject_type,
            subject_public_id=public_id,
            action=event.name,
            facts={"detail": detail} if detail else {},
            request_id=None if request_id == "-" else request_id,
        )
    )
    if event.ad is not None:
        db.add(
            AdEvent(
                ad_id=event.ad.ad_id,
                ad_version_id=event.ad.version_id,
                brief_id=event.ad.brief_id,
                event=event.ad.kind,
                facts=dict(event.ad.facts),
                created_by=event.user_id,
                occurred_at=moment,
            )
        )
