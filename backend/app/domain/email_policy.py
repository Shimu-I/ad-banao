"""Which email addresses may open an account (P3-13, invariant 11).

Pure rules: the caller passes the disposable lists and a DNS resolver. The verification code still proves that the
person owns the mailbox; these rules only refuse addresses that cannot be a lasting, real inbox.
"""

import re
from dataclasses import dataclass
from typing import Protocol

from email_validator import EmailNotValidError, validate_email

INVALID_SYNTAX = "invalid_syntax"
SPECIAL_USE_DOMAIN = "special_use_domain"
DISPOSABLE_DOMAIN = "disposable_domain"
UNDELIVERABLE_DOMAIN = "undeliverable_domain"
TYPO_SUSPECTED = "typo_suspected"

EMAIL_MAX_LENGTH = 254
GMAIL_DOMAINS = frozenset({"gmail.com", "googlemail.com"})

# The commonest mailbox providers for our users. A domain one edit away from one of these is probably a typo.
COMMON_DOMAINS = (
    "gmail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "icloud.com",
    "live.com",
    "msn.com",
    "aol.com",
    "ymail.com",
    "rocketmail.com",
    "googlemail.com",
    "protonmail.com",
    "proton.me",
    "mail.com",
    "gmx.com",
    "zoho.com",
    "yandex.com",
    "me.com",
    "mac.com",
    "yahoo.co.uk",
    "hotmail.co.uk",
)
# Very short candidates match too many real domains by one edit (x.com, me.com); skip them as suggestions.
MIN_SUGGESTION_LENGTH = 7
SWAP_PLACES = 2  # swapping two neighbouring letters changes exactly two places

# RFC 2606 / RFC 6761 names that never hold real mailboxes.
_SPECIAL_TLDS = frozenset({"test", "example", "invalid", "localhost", "local", "onion", "arpa", "internal"})
_SPECIAL_DOMAINS = frozenset({"example.com", "example.net", "example.org"})


class DnsResolver(Protocol):
    """Looks up mail records. Raises LookupError when the name does not exist, TimeoutError when DNS is slow."""

    def mx(self, name: str) -> list[str]:
        """MX hosts for the name; ["."] is a null MX; [] when the name has no MX records."""
        ...

    def a(self, name: str) -> list[str]:
        """IPv4 addresses for the name; [] when there are none."""
        ...


@dataclass(frozen=True)
class EmailVerdict:
    """The outcome for one address: accepted, or the reason it was refused."""

    accepted: bool
    normalized: str
    canonical: str
    reason: str | None = None
    suggestion: str | None = None
    deliverability_unknown: bool = False


def _split(address: str) -> tuple[str, str]:
    local, _, domain = address.strip().rpartition("@")
    return local, domain.lower().rstrip(".")


def normalize_address(address: str) -> str:
    """Trim and lower-case the domain; Gmail ignores case in the local part, so lower that too."""
    local, domain = _split(address)
    if domain in GMAIL_DOMAINS:
        local = local.lower()
    return f"{local}@{domain}"


def canonical_email(address: str) -> str:
    """The form used to spot one mailbox signing up twice: Gmail drops dots and a +tag in the local part."""
    local, domain = _split(address)
    local = local.lower()
    if domain in GMAIL_DOMAINS:
        local = local.split("+", 1)[0].replace(".", "")
        domain = "gmail.com"
    return f"{local}@{domain}"


def is_special_use(domain: str) -> bool:
    """True for reserved names (example.com, *.test, localhost) that never take real mail."""
    return domain in _SPECIAL_DOMAINS or domain.rsplit(".", 1)[-1] in _SPECIAL_TLDS


def _one_edit_apart(left: str, right: str) -> bool:
    """True when one insert, delete, substitution or swap of neighbours turns `left` into `right`."""
    if left == right or abs(len(left) - len(right)) > 1:
        return False
    if len(left) == len(right):
        diffs = [i for i, (a, b) in enumerate(zip(left, right, strict=True)) if a != b]
        if len(diffs) == 1:
            return True
        swapped = len(diffs) == SWAP_PLACES and diffs[1] == diffs[0] + 1
        return swapped and left[diffs[0]] == right[diffs[1]] and left[diffs[1]] == right[diffs[0]]
    shorter, longer = sorted((left, right), key=len)
    return any(longer[:index] + longer[index + 1 :] == shorter for index in range(len(longer)))


def suggest_domain(domain: str) -> str | None:
    """A common provider the domain is probably a typo of, or None."""
    if domain in COMMON_DOMAINS:
        return None
    for candidate in COMMON_DOMAINS:
        if len(candidate) >= MIN_SUGGESTION_LENGTH and _one_edit_apart(domain, candidate):
            return candidate
    return None


_LABEL = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")


def _valid_syntax(address: str, *, special: bool) -> bool:
    local, domain = _split(address)
    if special:
        # email-validator refuses reserved domains outright, so check the local part on a stand-in domain and the
        # labels of the reserved name here.
        if len(address) > EMAIL_MAX_LENGTH or not all(_LABEL.match(label) for label in domain.split(".")):
            return False
        address = f"{local}@example.com"
    try:
        validate_email(address, check_deliverability=False)
    except EmailNotValidError:
        return False
    return True


def _suffixes(domain: str) -> list[str]:
    parts = domain.split(".")
    return [".".join(parts[index:]) for index in range(len(parts) - 1)]


@dataclass(frozen=True)
class EmailPolicy:
    """The sign-up rules with their data. `resolver=None` skips the DNS step (tests, or DNS checks switched off)."""

    blocklist: frozenset[str]
    allowlist: frozenset[str]
    resolver: DnsResolver | None
    allow_special_use: bool

    def check(self, address: str, *, typo_confirmed: bool = False) -> EmailVerdict:
        """Apply the rules in order: special-use, syntax, typo, disposable, DNS."""
        normalized = normalize_address(address)
        canonical = canonical_email(address)
        _, domain = _split(normalized)
        reason, suggestion = self._static_problem(normalized, domain, typo_confirmed=typo_confirmed)
        if reason:
            return EmailVerdict(False, normalized, canonical, reason, suggestion)
        if is_special_use(domain):
            return EmailVerdict(True, normalized, canonical)  # reserved names never resolve, so DNS is skipped
        return self._check_dns(domain, normalized, canonical)

    def _static_problem(self, normalized: str, domain: str, *, typo_confirmed: bool) -> tuple[str | None, str | None]:
        """The first rule broken without asking DNS, as (reason, suggestion); (None, None) when none is."""
        special = is_special_use(domain)
        if special and not self.allow_special_use:
            return SPECIAL_USE_DOMAIN, None
        if not _valid_syntax(normalized, special=special):
            return INVALID_SYNTAX, None
        if special:
            # ".invalid" is guaranteed not to exist (RFC 6761).
            return (UNDELIVERABLE_DOMAIN if domain.rsplit(".", 1)[-1] == "invalid" else None), None
        # Typo before disposable: squatters register typo domains, and "did you mean gmail.com?" is the useful answer.
        suggestion = suggest_domain(domain)
        if suggestion and not typo_confirmed:
            return TYPO_SUSPECTED, suggestion
        suffixes = _suffixes(domain)
        if not any(name in self.allowlist for name in suffixes) and any(name in self.blocklist for name in suffixes):
            return DISPOSABLE_DOMAIN, None
        return None, None

    def _check_dns(self, domain: str, normalized: str, canonical: str) -> EmailVerdict:
        if self.resolver is None:
            return EmailVerdict(True, normalized, canonical)
        try:
            hosts = self.resolver.mx(domain)
            if hosts == ["."]:
                return EmailVerdict(False, normalized, canonical, UNDELIVERABLE_DOMAIN)
            if not hosts and not self.resolver.a(domain):
                return EmailVerdict(False, normalized, canonical, UNDELIVERABLE_DOMAIN)
        except TimeoutError:
            return EmailVerdict(True, normalized, canonical, deliverability_unknown=True)
        except LookupError:
            return EmailVerdict(False, normalized, canonical, UNDELIVERABLE_DOMAIN)
        return EmailVerdict(True, normalized, canonical)
