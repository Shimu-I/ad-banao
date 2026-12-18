"""In-process fakes for the outside world: an AI provider with scripted replies and a DNS resolver (P1-13).

Both are deterministic and record what they were asked, so a test can check the prompts or queries too.
"""

from __future__ import annotations

from collections.abc import Iterable


class ScriptedProvider:
    """An AI provider (app.domain.generation.Provider) that answers from a script (UT-INFRA-004).

    Each call returns the next reply; a reply that is an exception is raised instead. A call after the script ends
    fails the test, because the code asked the AI more often than the test expected.
    """

    name = "scripted"

    def __init__(self, replies: Iterable[str | Exception]) -> None:
        """Keep the replies in order."""
        self.replies = list(replies)
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        """Record the prompt and give the next scripted reply."""
        self.prompts.append(prompt)
        if not self.replies:
            raise AssertionError(f"no scripted reply left for call {len(self.prompts)}")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class NxDomainError(LookupError):
    """The name does not exist (NXDOMAIN)."""


class DnsTimeoutError(TimeoutError):
    """The resolver did not answer in time."""


class FakeResolver:
    """A DNS resolver with configured answers (UT-INFRA-006); unknown names are NXDOMAIN.

    The real resolver for sign-up email checks arrives in P3 with the same `mx` and `a` methods.
    """

    def __init__(self) -> None:
        """Start with no names."""
        self._records: dict[str, dict[str, list[str]]] = {}
        self._timeouts: set[str] = set()
        self.queries: list[tuple[str, str]] = []

    @staticmethod
    def _name(name: str) -> str:
        return name.strip().rstrip(".").lower()

    def add_mx(self, name: str, hosts: list[str]) -> None:
        """MX hosts for a name; `["."]` is a null MX (the domain takes no mail)."""
        self._records.setdefault(self._name(name), {}).setdefault("mx", []).extend(hosts)

    def add_a(self, name: str, addresses: list[str]) -> None:
        """A (IPv4) addresses for a name."""
        self._records.setdefault(self._name(name), {}).setdefault("a", []).extend(addresses)

    def add_timeout(self, name: str) -> None:
        """Every query for this name times out."""
        self._timeouts.add(self._name(name))

    def _answer(self, kind: str, name: str) -> list[str]:
        key = self._name(name)
        self.queries.append((kind, key))
        if key in self._timeouts:
            raise DnsTimeoutError(f"{kind} {key}: timed out")
        if key not in self._records:
            raise NxDomainError(key)
        return list(self._records[key].get(kind, []))

    def mx(self, name: str) -> list[str]:
        """MX hosts; [] when the name exists without MX records."""
        return self._answer("mx", name)

    def a(self, name: str) -> list[str]:
        """A addresses; [] when the name exists without A records."""
        return self._answer("a", name)
