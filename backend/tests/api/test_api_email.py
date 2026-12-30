"""Sign-up email policy over HTTP (docs/testing/api.md API-EMAIL-001/002; security.md SEC-EMAIL-002)."""

import pytest
from sqlalchemy import select

from app.api.v1.deps import get_email_policy
from app.core.config import get_settings
from app.db.models import User
from app.services.email_policy import build_email_policy
from tests.api.conftest import PASSWORD

SIGNUP = "/api/v1/auth/signup"


@pytest.fixture
def dns(api_app, fake_dns):
    """Sign-up uses the fake resolver: only the names a test adds exist."""
    api_app.dependency_overrides[get_email_policy] = lambda: build_email_policy(get_settings(), resolver=fake_dns)
    return fake_dns


def _sign_up(client, email, **extra):
    return client.post(SIGNUP, json={"email": email, "password": PASSWORD, "display_name": "Rumi", **extra})


def _account_exists(db_session, email):
    return db_session.scalar(select(User.id).where(User.email == email)) is not None


@pytest.mark.tc("API-EMAIL-001", "SEC-EMAIL-002")
def test_disposable_address_refused(anonymous, dns, db_session):
    response = _sign_up(anonymous, "x@mailinator.com")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "disposable_email"
    assert not _account_exists(db_session, "x@mailinator.com")


@pytest.mark.tc("API-EMAIL-002", "SEC-EMAIL-002")
def test_undeliverable_domain_refused(anonymous, dns, db_session):
    for address in ("x@no-mx-domain.invalid", "x@no-mx-domain.com"):  # reserved name, and a name the fake DNS lacks
        response = _sign_up(anonymous, address)

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "undeliverable_domain"
        assert not _account_exists(db_session, address)


@pytest.mark.tc("API-EMAIL-002")
def test_deliverable_domain_accepted(anonymous, dns):
    dns.add_mx("rumi-shop.com", ["mx.rumi-shop.com"])

    assert _sign_up(anonymous, "owner@rumi-shop.com").status_code == 201


@pytest.mark.tc("API-EMAIL-001")
def test_typo_domain_needs_confirmation(anonymous, dns):
    dns.add_mx("gmal.com", ["mx.gmal.com"])

    first = _sign_up(anonymous, "seller@gmal.com")
    confirmed = _sign_up(anonymous, "seller@gmal.com", confirm_email_domain=True)

    assert first.status_code == 422
    assert first.json()["error"]["code"] == "email_typo"
    assert first.json()["error"]["details"]["suggestion"] == "gmail.com"
    assert confirmed.status_code == 201
