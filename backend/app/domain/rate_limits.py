"""Rate limits as pure rules: how many hits a fixed window allows, and who counts as one caller. No I/O."""

import ipaddress
import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta


@dataclass(frozen=True)
class Rate:
    """How many hits are allowed in each window. Windows are fixed: a five-minute one starts at :00, :05, :10, ..."""

    times: int
    window: timedelta

    def window_start(self, now: datetime) -> datetime:
        """When the window that holds this moment began."""
        seconds = self.window.total_seconds()
        return datetime.fromtimestamp(now.timestamp() // seconds * seconds, UTC)

    def seconds_left(self, now: datetime) -> int:
        """Whole seconds until the next window, at least one."""
        return max(1, math.ceil((self.window_start(now) + self.window - now).total_seconds()))


@dataclass(frozen=True)
class Limit:
    """The rates of one group of routes; routes that share a scope share its counters.

    Attributes:
        scope: The group's name, such as `auth:login`.
        per_ip: What one network address may do.
        per_account: What may be done to, or by, one account, from any address.
    """

    scope: str
    per_ip: Rate
    per_account: Rate | None = None


@dataclass(frozen=True)
class Caller:
    """Who makes a request: the network address, and the account it signs in to or is signed in as, when known."""

    address: str
    account: str | None = None
    user_id: int | None = None


_FIVE_MINUTES = timedelta(minutes=5)

SIGN_IN = Limit("auth:login", per_ip=Rate(10, _FIVE_MINUTES), per_account=Rate(5, _FIVE_MINUTES))
ADMIN_SIGN_IN = Limit("auth:admin-login", per_ip=Rate(10, _FIVE_MINUTES), per_account=Rate(5, _FIVE_MINUTES))
SIGN_UP = Limit("auth:signup", per_ip=Rate(10, _FIVE_MINUTES), per_account=Rate(5, _FIVE_MINUTES))
# Codes also lock after 5 wrong tries each; this stops someone who keeps asking for new ones.
EMAIL_CODE = Limit("auth:code", per_ip=Rate(20, _FIVE_MINUTES), per_account=Rate(10, _FIVE_MINUTES))
PASSWORD_RESET = Limit("auth:password-reset", per_ip=Rate(10, _FIVE_MINUTES), per_account=Rate(5, _FIVE_MINUTES))
# Mobile networks put many people behind one address, so the shared limit is wider than one person's.
AI = Limit("ai", per_ip=Rate(60, _FIVE_MINUTES), per_account=Rate(20, _FIVE_MINUTES))
# The editor asks at most once per pause in the typing: one every two seconds for five minutes is steady work.
PREVIEW = Limit("render:preview", per_ip=Rate(600, _FIVE_MINUTES), per_account=Rate(150, _FIVE_MINUTES))


def network_of(address: str) -> str:
    """What counts as one address: an IPv4 address, or the /64 network one IPv6 customer can choose from freely."""
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return address  # not an address at all (a test client, a socket): counted as it is
    if isinstance(parsed, ipaddress.IPv4Address):
        return str(parsed)
    if parsed.ipv4_mapped is not None:
        return str(parsed.ipv4_mapped)
    return str(ipaddress.ip_network((parsed.packed, 64), strict=False))
