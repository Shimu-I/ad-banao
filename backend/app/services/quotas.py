"""QuotaService: count what a person uses of a daily allowance, and refuse it when the day's share is used up.

The units are counted before the work starts, so parallel tries cannot pass the limit together, and are given back when
the work fails. The counts live in the database: they survive a restart and hold for every copy of the app.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime

from app.core.config import Settings
from app.core.errors import QuotaExceededError
from app.domain.quotas import QuotaKind, quota_day, seconds_to_next_day
from app.repositories import QuotaRepository
from app.services.uow import UnitOfWork

NAMES = {QuotaKind.AI_BACKGROUND: "AI backgrounds", QuotaKind.AD_VARIANTS: "sets of suggested ads"}


class QuotaService:
    """The daily allowances of one request.

    Args:
        units: Opens a unit of work; each count commits on its own, before the work it pays for.
        settings: Where the limits are set.
    """

    def __init__(self, units: Callable[[], UnitOfWork], settings: Settings) -> None:
        """Keep the unit of work source and the settings."""
        self._units = units
        self._settings = settings

    def consume(self, user_id: int, kind: QuotaKind, n: int = 1) -> date:
        """Count n units for today and return the day they count for, which `refund` needs.

        Raises:
            QuotaExceededError: Today's allowance does not have n units left; nothing was counted.
        """
        if n < 1:
            raise ValueError("a use counts for at least one unit")
        now, limit = datetime.now(UTC), self._limit(kind)
        day = quota_day(now)
        with self._units() as uow:
            allowed = QuotaRepository(uow.session).consume(user_id, day, kind, n, limit)
            uow.commit()
        if not allowed:
            raise QuotaExceededError(
                f"You have made {limit} {NAMES[kind]} today. Please try again tomorrow.",
                retry_after=seconds_to_next_day(now),
            )
        return day

    def refund(self, user_id: int, kind: QuotaKind, day: date, n: int = 1) -> None:
        """Give n units back to the day they were taken from."""
        with self._units() as uow:
            QuotaRepository(uow.session).refund(user_id, day, kind, n)
            uow.commit()

    @contextmanager
    def turn(self, user_id: int, kind: QuotaKind) -> Iterator[None]:
        """Count one unit for the work in the block, and give it back when the block raises."""
        day, worked = self.consume(user_id, kind), False
        try:
            yield
            worked = True
        finally:
            if not worked:
                self.refund(user_id, kind, day)

    def _limit(self, kind: QuotaKind) -> int:
        ai = self._settings.ai
        return {
            QuotaKind.AI_BACKGROUND: ai.background_daily_limit,
            QuotaKind.AD_VARIANTS: ai.variants_daily_limit,
        }[kind]
