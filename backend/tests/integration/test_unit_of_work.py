"""The unit of work owns the transaction: an error rolls back every write and drops the collected events (P2-03)."""

import pytest
from sqlalchemy import func, select

from app.db.models import User
from app.domain.events import SIGNUP, DomainEvent
from app.services.uow import UnitOfWork

EMAILS = ("uow-one@example.com", "uow-two@example.com")


class _ServiceError(Exception):
    """The failure the service raises after its writes."""


def _sign_up_two_then_fail(session, publish) -> None:
    """A stand-in service: two writes and an event inside one unit of work, then an error."""
    with UnitOfWork(lambda: session, publish) as uow:
        users = uow.repository(User)
        for email in EMAILS:
            users.add(User(email=email, password_hash="x", display_name="Unit of work"))
        uow.session.flush()  # both rows really reached the database before the failure
        uow.record(DomainEvent(SIGNUP, detail="should never be published"))
        raise _ServiceError


@pytest.mark.tc("IT-UOW-001")
def test_an_error_after_two_writes_persists_nothing_and_publishes_nothing(db_session):
    published: list[DomainEvent] = []

    with pytest.raises(_ServiceError):
        _sign_up_two_then_fail(db_session, published.extend)

    assert db_session.scalar(select(func.count(User.id)).where(User.email.in_(EMAILS))) == 0
    assert published == []
