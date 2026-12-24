"""Builds the sign-up email policy from settings, the shipped domain lists and the DNS resolver (P3-13)."""

from app.core.config import Settings
from app.domain.email_policy import DnsResolver, EmailPolicy
from app.providers.dns import disposable_domains, system_resolver


def build_email_policy(settings: Settings, resolver: DnsResolver | None = None) -> EmailPolicy:
    """The policy for this deployment. `resolver` replaces the system DNS (tests pass a fake one)."""
    blocklist, allowlist = disposable_domains()
    if resolver is None and settings.auth.email_dns_check:
        resolver = system_resolver()
    return EmailPolicy(
        blocklist=blocklist,
        allowlist=allowlist,
        resolver=resolver,
        allow_special_use=settings.app.env != "production",
    )
