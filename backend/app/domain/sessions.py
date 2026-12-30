"""Rules of sign-in sessions: how long they last, and what is remembered about the browser."""

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.domain.rate_limits import network_of

LIFETIME = timedelta(days=14)
IDLE_LIMIT = timedelta(days=7)
SEEN_EVERY = timedelta(hours=1)
"""How far behind `last_seen_at` may be: writing it on every request would cost one UPDATE each."""

USER_AGENT_LENGTH = 300


@dataclass(frozen=True)
class Browser:
    """Who signs in: the browser's own description and its network address, when known."""

    user_agent: str | None = None
    address: str | None = None

    def short_user_agent(self) -> str | None:
        """The description, cut to what is stored."""
        return (self.user_agent or "")[:USER_AGENT_LENGTH] or None

    def address_hash(self, token: str) -> str | None:
        """A digest that tells whether this session still comes from the same network.

        The session token is part of it and is stored nowhere, so nobody can find the address by trying all of them, or
        find the sessions of one address.
        """
        if self.address is None:
            return None
        return hashlib.sha256(f"{token}:{network_of(self.address)}".encode()).hexdigest()


def has_ended(*, created_at: datetime, last_seen_at: datetime, expires_at: datetime, now: datetime) -> bool:
    """True after 14 days, or after 7 days without a request."""
    return now >= min(expires_at, created_at + LIFETIME, last_seen_at + IDLE_LIMIT)


def should_mark_seen(last_seen_at: datetime, now: datetime) -> bool:
    """True when `last_seen_at` is an hour old or older."""
    return now - last_seen_at >= SEEN_EVERY
