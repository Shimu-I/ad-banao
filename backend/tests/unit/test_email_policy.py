"""Sign-up email policy: syntax, special-use, disposable, typo and DNS rules (P3-13)."""

import pytest

from app.domain.email_policy import EmailPolicy, canonical_email, normalize_address, suggest_domain
from tests.support.fakes import FakeResolver

BLOCK = frozenset({"mailinator.com", "both-lists.com"})
ALLOW = frozenset({"both-lists.com"})


def _policy(resolver: FakeResolver | None = None, *, production: bool = True) -> EmailPolicy:
    return EmailPolicy(blocklist=BLOCK, allowlist=ALLOW, resolver=resolver, allow_special_use=not production)


def _mail_ok(resolver: FakeResolver, *domains: str) -> FakeResolver:
    for domain in domains:
        resolver.add_mx(domain, [f"mx.{domain}"])
    return resolver


@pytest.mark.tc("UT-EMAIL-001")
def test_normalisation_lowers_the_domain_and_gmail_local_part():
    assert normalize_address(" Alice@Gmail.COM ") == "alice@gmail.com"
    assert normalize_address(" Alice@Shop.COM ") == "Alice@shop.com"


@pytest.mark.tc("UT-EMAIL-002")
@pytest.mark.parametrize("address", ["a@b", "a@@b.com", "a b@c.com", "a@-b.com", "x" * 245 + "@gmail.com"])
def test_syntax_rejects(address, fake_dns):
    verdict = _policy(fake_dns).check(address)

    assert not verdict.accepted
    assert verdict.reason == "invalid_syntax"


@pytest.mark.tc("UT-EMAIL-003")
@pytest.mark.parametrize("address", ["x@mailinator.com", "x@sub.mailinator.com"])
def test_disposable_domain_rejected(address, fake_dns):
    verdict = _policy(fake_dns).check(address)

    assert (verdict.accepted, verdict.reason) == (False, "disposable_domain")


@pytest.mark.tc("UT-EMAIL-004")
def test_allow_list_beats_block_list(fake_dns):
    verdict = _policy(_mail_ok(fake_dns, "both-lists.com")).check("x@both-lists.com")

    assert verdict.accepted


@pytest.mark.tc("UT-EMAIL-005")
def test_no_mx_and_no_a_is_undeliverable(fake_dns):
    verdict = _policy(fake_dns).check("x@no-such-shop.com")

    assert (verdict.accepted, verdict.reason) == (False, "undeliverable_domain")


@pytest.mark.tc("UT-EMAIL-005")
def test_domain_without_mx_but_with_a_record_is_deliverable(fake_dns):
    fake_dns.add_mx("shop.com.bd", [])
    fake_dns.add_a("shop.com.bd", ["203.0.113.7"])

    assert _policy(fake_dns).check("x@shop.com.bd").accepted


@pytest.mark.tc("UT-EMAIL-006")
def test_null_mx_is_undeliverable(fake_dns):
    fake_dns.add_mx("nomail.com", ["."])
    fake_dns.add_a("nomail.com", ["203.0.113.8"])

    verdict = _policy(fake_dns).check("x@nomail.com")

    assert (verdict.accepted, verdict.reason) == (False, "undeliverable_domain")


@pytest.mark.tc("UT-EMAIL-007")
def test_dns_timeout_accepts_with_unknown_deliverability(fake_dns):
    fake_dns.add_timeout("slow-dns.com")

    verdict = _policy(fake_dns).check("x@slow-dns.com")

    assert verdict.accepted
    assert verdict.deliverability_unknown


@pytest.mark.tc("UT-EMAIL-008")
@pytest.mark.parametrize(("address", "suggestion"), [("x@gmial.com", "gmail.com"), ("x@yaho.com", "yahoo.com")])
def test_typo_needs_confirmation(address, suggestion, fake_dns):
    _mail_ok(fake_dns, "gmial.com", "yaho.com")
    policy = _policy(fake_dns)

    first = policy.check(address)
    confirmed = policy.check(address, typo_confirmed=True)

    assert (first.accepted, first.reason, first.suggestion) == (False, "typo_suspected", suggestion)
    assert confirmed.accepted


@pytest.mark.tc("UT-EMAIL-008")
@pytest.mark.parametrize("domain", ["gmail.com", "mail.com", "x.com", "shop.com.bd"])
def test_no_typo_suggestion_for_real_or_distant_domains(domain):
    assert suggest_domain(domain) is None


@pytest.mark.tc("UT-EMAIL-009")
@pytest.mark.parametrize("address", ["x@example.com", "x@test", "x@localhost", "x@adbanao.test"])
def test_special_use_domains_rejected_in_production(address, fake_dns):
    verdict = _policy(fake_dns, production=True).check(address)

    assert (verdict.accepted, verdict.reason) == (False, "special_use_domain")


@pytest.mark.tc("UT-EMAIL-009")
def test_adbanao_test_allowed_outside_production_without_dns(fake_dns):
    verdict = _policy(fake_dns, production=False).check("seller@demo.adbanao.test")

    assert verdict.accepted
    assert fake_dns.queries == []


@pytest.mark.tc("UT-EMAIL-005")
def test_reserved_invalid_domain_is_undeliverable_without_dns(fake_dns):
    verdict = _policy(fake_dns, production=False).check("x@no-mx-domain.invalid")

    assert (verdict.accepted, verdict.reason) == (False, "undeliverable_domain")
    assert fake_dns.queries == []


@pytest.mark.tc("UT-EMAIL-010")
def test_plus_addressing_accepted_with_gmail_canonical_form(fake_dns):
    verdict = _policy(_mail_ok(fake_dns, "gmail.com")).check("a+shop@gmail.com")

    assert verdict.accepted
    assert verdict.canonical == "a@gmail.com"
    assert canonical_email("A.Li+promo@GoogleMail.com") == "ali@gmail.com"
    assert canonical_email("a+shop@yahoo.com") == "a+shop@yahoo.com"
