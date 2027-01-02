"""RateLimiter: count a request against its limits, and refuse it when one is used up.

Every try counts, also a successful one, before the work starts: parallel guesses cannot slip past a counter that is
only raised afterwards. Counters live in the database, so they survive a restart and hold for every copy of the app.
"""

import hashlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from app.core.errors import RateLimitedError
from app.domain import events
from app.domain.events import DomainEvent
from app.domain.rate_limits import Caller, Limit, Rate, network_of
from app.domain.sentences import say
from app.repositories import RateLimitRepository
from app.services.uow import UnitOfWork

KEEP = timedelta(days=1)


class RateLimiter:
    """Checks the limits of one request.

    Args:
        units: Opens a unit of work; each check commits on its own, so a refused or failed request still counts.
    """

    def __init__(self, units: Callable[[], UnitOfWork]) -> None:
        """Keep the unit of work source."""
        self._units = units

    def hit(self, limit: Limit, caller: Caller) -> None:
        """Count one request, or raise RateLimitedError with the seconds to wait.

        The address comes first and a refusal there ends the check, so a blocked address cannot go on using up
        somebody else's account limit.
        """
        self._count(limit, limit.per_ip, "address", network_of(caller.address), caller)
        if limit.per_account is not None and caller.account:
            self._count(limit, limit.per_account, "account", caller.account, caller)

    def _count(self, limit: Limit, rate: Rate, kind: str, who: str, caller: Caller) -> None:
        now = datetime.now(UTC)
        # A digest: the table needs to tell callers apart, not to keep their addresses and emails.
        digest = hashlib.sha256(who.encode()).hexdigest()
        with self._units() as uow:
            buckets = RateLimitRepository(uow.session)
            count = buckets.hit(f"{limit.scope}:{kind}:{digest}", rate.window_start(now))
            if count == 1:
                buckets.delete_before(now - KEEP)
            if count == rate.times + 1:  # once a window, so an attack cannot flood the activity log
                uow.record(DomainEvent(events.RATE_LIMITED, caller.user_id, f"{limit.scope}, one {kind}"))
            uow.commit()
        if count > rate.times:
            wait = rate.seconds_left(now)
            raise RateLimitedError(say("limit.too_many_tries", seconds=wait), retry_after=wait)
