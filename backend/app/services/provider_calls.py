"""ProviderCalls: the AI router's calls per provider and day, kept in the database (P5-08, ADR 0048).

The counts survive a restart and hold for every copy of the app. Each one commits by itself before the call it stands
for, so no transaction is open while a provider is asked.
"""

import logging
from collections.abc import Callable
from datetime import date

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.domain.generation import ProviderError
from app.repositories import ProviderCallRepository
from app.services.uow import UnitOfWork

logger = logging.getLogger(__name__)


class ProviderCalls:
    """The router's call counts (`app.ai.router.CallCounts`) in the table ai_provider_usage.

    Args:
        sessions: Opens a session of its own for each count, apart from the request's.
    """

    def __init__(self, sessions: Callable[[], Session]) -> None:
        """Keep the session source."""
        self._sessions = sessions

    def take(self, provider: str, day: date, limit: int | None) -> bool:
        """Count one call; False when the day's limit is reached.

        Raises:
            ProviderError: The database did not answer. An uncounted call could pass the limit, so none is made and
                the caller goes on without an AI.
        """
        try:
            with UnitOfWork(self._sessions) as uow:
                allowed = ProviderCallRepository(uow.session).take(provider, day, limit)
                uow.commit()
        except SQLAlchemyError as exc:
            logger.warning("the calls of %s could not be counted: %s", provider, type(exc).__name__)
            raise ProviderError("today's calls could not be counted") from exc
        return allowed

    def used(self, provider: str, day: date) -> int:
        """How many calls the provider got on the day."""
        with UnitOfWork(self._sessions) as uow:
            return ProviderCallRepository(uow.session).used(provider, day)
