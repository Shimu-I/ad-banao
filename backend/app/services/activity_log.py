"""Publishes committed domain events to the activity log, the audit trail the admin pages read."""

import logging
from collections.abc import Sequence

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import activity
from app.domain.events import DomainEvent
from app.services.uow import Publisher

log = logging.getLogger(__name__)


def activity_log(session: Session) -> Publisher:
    """A publisher that writes each event as one activity line, in its own short transaction on session.

    The change the events describe is already committed when this runs, so a failure to write the lines is logged
    and does not turn the person's finished request into an error.
    """

    def publish(events: Sequence[DomainEvent]) -> None:
        try:
            for event in events:
                activity.record(session, event.name, event.user_id, actor_id=event.actor_id, detail=event.detail)
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            log.exception("activity log: could not write %d event(s)", len(events))

    return publish
