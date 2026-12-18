"""DNS lookups for the sign-up email check (P3-13), and the disposable-domain lists shipped in app/data.

Answers are cached in this process for a day so repeated sign-ups from one domain cost one lookup. Lookups time out
after 2 s; the email policy then accepts the address with deliverability unknown (the emailed code still decides).
"""

import time
from functools import lru_cache
from pathlib import Path

import dns.exception
import dns.resolver

DATA = Path(__file__).resolve().parents[1] / "data"
TIMEOUT_SECONDS = 2.0
CACHE_SECONDS = 86_400


class DomainNotFoundError(LookupError):
    """The name does not exist (NXDOMAIN)."""


class DnspythonResolver:
    """`DnsResolver` (app/domain/email_policy.py) backed by dnspython, with a per-process TTL cache."""

    def __init__(self, timeout: float = TIMEOUT_SECONDS) -> None:
        """Use the system's DNS servers with a short overall timeout."""
        self._resolver = dns.resolver.Resolver()
        self._resolver.lifetime = timeout
        self._cache: dict[tuple[str, str], tuple[float, list[str] | None]] = {}

    def _lookup(self, kind: str, name: str) -> list[str]:
        key = (kind, name.lower().rstrip("."))
        cached = self._cache.get(key)
        if cached and cached[0] > time.monotonic():
            if cached[1] is None:
                raise DomainNotFoundError(name)
            return list(cached[1])
        try:
            answer = self._resolver.resolve(key[1], kind)
            records = [record.to_text().split()[-1] for record in answer]
        except dns.resolver.NXDOMAIN:
            self._cache[key] = (time.monotonic() + CACHE_SECONDS, None)
            raise DomainNotFoundError(name) from None
        except dns.resolver.NoAnswer:
            records = []
        except (dns.exception.Timeout, dns.resolver.NoNameservers) as exc:
            raise TimeoutError(f"{kind} {name}: no answer in time") from exc
        self._cache[key] = (time.monotonic() + CACHE_SECONDS, records)
        return list(records)

    def mx(self, name: str) -> list[str]:
        """MX exchange hosts; a null MX comes back as ["."]."""
        return self._lookup("MX", name)

    def a(self, name: str) -> list[str]:
        """IPv4 addresses."""
        return self._lookup("A", name)


def _read_domains(file_name: str) -> frozenset[str]:
    lines = (DATA / file_name).read_text(encoding="utf-8").splitlines()
    return frozenset(line.strip().lower() for line in lines if line.strip() and not line.startswith("#"))


@lru_cache(maxsize=1)
def disposable_domains() -> tuple[frozenset[str], frozenset[str]]:
    """The (blocklist, allowlist) pair, read once per process."""
    return _read_domains("disposable_email_blocklist.conf"), _read_domains("disposable_email_allowlist.conf")


@lru_cache(maxsize=1)
def system_resolver() -> DnspythonResolver:
    """One shared resolver, so its cache serves every request."""
    return DnspythonResolver()
