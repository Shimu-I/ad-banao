"""The unit of work: one session and one transaction per use case, with domain events published after commit.

    with UnitOfWork(sessions, publish) as uow:
        ad = uow.repository(Ad).get(ad_id)
        ...
        uow.record(DomainEvent(events.AD_APPROVED, user_id, ad.product.name))
        uow.commit()

Leaving the block without `commit()`, or with an exception, rolls back every write and drops the recorded events, so
nothing is published for work that did not happen. Network calls belong before or after the block, never inside it.
"""

from collections.abc import Callable, Sequence
from types import TracebackType
from typing import Self, TypeVar

from sqlalchemy.orm import Session

from app.db.session import Base
from app.domain.events import DomainEvent
from app.repositories.base import Repository

T = TypeVar("T", bound=Base)

Publisher = Callable[[Sequence[DomainEvent]], None]
"""Receives the events of a committed unit of work, in the order they were recorded."""


class UnitOfWork:
    """Owns the session and transaction of one use case.

    Args:
        session_factory: Opens the session (the app's sessionmaker, or a test session).
        publish: Called with the recorded events after a successful commit; None publishes nothing.
    """

    def __init__(self, session_factory: Callable[[], Session], publish: Publisher | None = None) -> None:
        """Keep the factory and the publisher; the session opens when the block starts."""
        self._session_factory = session_factory
        self._publish = publish
        self._events: list[DomainEvent] = []
        self._session: Session | None = None

    @property
    def session(self) -> Session:
        """The open session; only inside the `with` block."""
        if self._session is None:
            raise RuntimeError("the unit of work is not open; use it in a with block")
        return self._session

    def __enter__(self) -> Self:
        """Open the session and start collecting events."""
        self._session = self._session_factory()
        self._events = []
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, traceback: TracebackType | None
    ) -> None:
        """Roll back whatever was not committed (always on an exception), drop its events and close the session."""
        session = self.session
        try:
            session.rollback()
        finally:
            self._events = []
            session.close()
            self._session = None

    def repository(self, model: type[T]) -> Repository[T]:
        """A repository for model on this unit of work's session."""
        return Repository(self.session, model)

    def record(self, event: DomainEvent) -> None:
        """Remember an event; it is published only if the unit of work commits."""
        self._events.append(event)

    def commit(self) -> None:
        """Commit the transaction, then publish the events recorded so far."""
        self.session.commit()
        published, self._events = self._events, []
        if self._publish is not None and published:
            self._publish(published)
