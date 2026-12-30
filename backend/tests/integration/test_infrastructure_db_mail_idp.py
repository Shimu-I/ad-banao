"""Test infrastructure: per-test rollback, mail sink, fake identity provider (IT-INFRA-*; P1-13)."""

import secrets
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from joserfc import jwt
from joserfc.jwk import KeySet
from sqlalchemy import func, select, text

from app.core.config import Settings, get_settings
from app.db.models import User
from app.providers.mail import send_mail
from tests.support.plugin import make_app

ROLLBACK_EMAIL = "rollback-probe@example.test"


@pytest.mark.tc("IT-INFRA-002")
def test_a_writes_a_user_and_commits(db_session, model_factories):
    model_factories.UserFactory.create_sync(email=ROLLBACK_EMAIL)
    db_session.commit()

    assert db_session.scalar(select(func.count()).select_from(User).where(User.email == ROLLBACK_EMAIL)) == 1


@pytest.mark.tc("IT-INFRA-002")
def test_b_sees_nothing_of_test_a(db_session):
    assert db_session.scalar(select(func.count()).select_from(User).where(User.email == ROLLBACK_EMAIL)) == 0


@pytest.mark.tc("IT-INFRA-002")
def test_the_app_shares_the_rolled_back_session(db_session, model_factories, app_client):
    user = model_factories.UserFactory.create_sync()

    seen = db_session.scalar(select(User.email).where(User.id == user.id))

    assert seen == user.email
    assert app_client.get("/health/db").status_code == 200


@pytest.mark.tc("IT-INFRA-005")
def test_mail_sink_keeps_messages_and_the_test_route_returns_the_latest(mail_sink):
    settings = get_settings()
    send_mail(settings, "Seller@Example.test", "Your code", "Code 111111")
    send_mail(settings, "seller@example.test", "Your code", "Code 222222")
    send_mail(settings, "other@example.test", "Hello", "Not for the seller")

    with TestClient(make_app()) as client:
        latest = client.get("/test/mail/latest", params={"to": "SELLER@example.test"})
        nobody = client.get("/test/mail/latest", params={"to": "nobody@example.test"})

    assert latest.status_code == 200
    assert latest.json()["text"] == "Code 222222"
    assert latest.json()["subject"] == "Your code"
    assert nobody.status_code == 404
    assert [message["text"] for message in mail_sink.messages("seller@example.test")] == ["Code 111111", "Code 222222"]
    assert settings.email_enabled


@pytest.mark.tc("IT-INFRA-005", "SEC-AUTHZ-006")
@pytest.mark.parametrize("app_env", ["development", "production"])
def test_the_mail_route_does_not_exist_outside_test(monkeypatch, mail_sink, app_env):
    monkeypatch.setenv("APP_ENV", app_env)
    get_settings.cache_clear()
    if app_env == "production":
        monkeypatch.setattr("app.factory.check_production_settings", lambda settings: None)

    with TestClient(make_app()) as client:
        response = client.get("/test/mail/latest", params={"to": "seller@example.test"})

    assert response.status_code == 404


@pytest.mark.tc("IT-INFRA-005")
def test_production_refuses_the_mail_sink():
    settings = Settings(app_env="production", mail_sink="file", _env_file=None)

    assert any("MAIL_SINK" in problem for problem in settings.production_problems())


@pytest.mark.tc("IT-INFRA-007")
def test_fake_identity_provider_full_exchange_over_http(fake_idp):
    nonce, state = secrets.token_urlsafe(8), secrets.token_urlsafe(8)
    redirect_uri = "http://localhost:5173/auth/callback"
    with httpx.Client(base_url=fake_idp.url, timeout=5) as client:
        discovery = client.get("/.well-known/openid-configuration").json()
        keys = KeySet.import_key_set(client.get("/jwks").json())
        authorize = client.get(
            "/authorize",
            params={"client_id": fake_idp.client_id, "redirect_uri": redirect_uri, "response_type": "code",
                    "scope": "openid email profile", "state": state, "nonce": nonce,
                    "login_hint": "seller@example.test"},
        )  # fmt: skip
        callback = urlparse(authorize.headers["location"])
        query = parse_qs(callback.query)
        token_form = {"grant_type": "authorization_code", "code": query["code"][0], "redirect_uri": redirect_uri,
                      "client_id": fake_idp.client_id, "client_secret": fake_idp.client_secret}  # fmt: skip
        tokens = client.post("/token", data=token_form)
        reused = client.post("/token", data=token_form)

    assert discovery["issuer"] == fake_idp.url
    assert authorize.status_code == 302
    assert f"{callback.scheme}://{callback.netloc}{callback.path}" == redirect_uri
    assert query["state"] == [state]
    assert tokens.status_code == 200
    claims = jwt.decode(tokens.json()["id_token"], keys).claims
    assert claims["iss"] == fake_idp.url
    assert claims["aud"] == fake_idp.client_id
    assert claims["nonce"] == nonce
    assert claims["email"] == "seller@example.test"
    assert claims["email_verified"] is True
    assert claims["exp"] > claims["iat"]
    assert reused.status_code == 400
    assert reused.json()["error"] == "invalid_grant"


def _outer_transaction_open(db_session) -> bool:
    """Ask the driver itself, because SQLAlchemy does not see a rollback issued on the shared connection."""
    raw = db_session.bind.connection.driver_connection
    if hasattr(raw, "in_transaction"):  # sqlite3
        return bool(raw.in_transaction)
    return bool(raw.info.transaction_status != 0)  # psycopg: 0 is IDLE, outside any transaction


@pytest.mark.tc("REG-010")
@pytest.mark.tc("IT-INFRA-002")
def test_app_client_keeps_the_outer_transaction_open(db_session, app_client):
    # psycopg opens the database transaction at the first statement, so make it real before the request.
    db_session.execute(text("select 1"))
    assert _outer_transaction_open(db_session)

    response = app_client.get("/health")

    assert response.status_code == 200
    assert _outer_transaction_open(db_session)
