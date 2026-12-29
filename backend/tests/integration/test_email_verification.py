import re
from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("pydantic_settings")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.models import OneTimeCode, User
from app.db.session import Base, make_sessionmaker
from app.providers.mail import MailError
from tests.support.plugin import make_app, shared_engine

app = make_app()
engine = shared_engine()
SessionLocal = make_sessionmaker(engine)

PASSWORD = "blue-River-42"


@pytest.fixture(autouse=True)
def _tables():
    """These tests use the app's own engine; create its tables so the file also passes when run on its own."""
    Base.metadata.create_all(bind=engine)


@pytest.fixture
def mail(monkeypatch):
    """Email switched on, with a fake sender that keeps what would have been sent."""
    monkeypatch.setenv("BREVO_API_KEY", "test-key")
    monkeypatch.setenv("MAIL_FROM_EMAIL", "hello@example.com")
    get_settings.cache_clear()
    sent = []
    monkeypatch.setattr(
        "app.services.auth.send_mail", lambda settings, to, subject, text: sent.append((to, subject, text))
    )
    yield sent
    get_settings.cache_clear()


def _signup(name):
    """An account made the old way (before sign-up waited for its code): signed in, address not yet confirmed.

    The sign-up route now makes no account while email is on, so the account is added directly and signed in
    through the login route, then a code is emailed with "Send again" like the "Confirm your email" box does.
    """
    from app.domain.security import hash_password

    email = f"{name}@example.com"
    with SessionLocal() as db:
        db.add(User(email=email, password_hash=hash_password(PASSWORD), display_name=name))
        db.commit()
    c = TestClient(app)
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    user = r.json()
    if user["needs_email_verification"]:
        _age_last_send(email, 120)
        sent = c.post("/api/v1/auth/email/send")
        assert sent.status_code in (204, 502), sent.text
    return c, user


def _code(sent):
    return re.search(r"\b(\d{6})\b", sent[-1][2]).group(1)


def _age_last_send(email, seconds):
    with SessionLocal() as db:
        user = db.query(User).filter_by(email=email).one()
        for sent in db.query(OneTimeCode).filter_by(user_id=user.id):
            sent.sent_at = datetime.now(UTC) - timedelta(seconds=seconds)
        db.commit()


@pytest.mark.tc("API-EMAIL-012")
def test_without_email_set_up_nobody_is_asked_to_confirm():
    get_settings.cache_clear()
    c, user = _signup("ev_off")
    assert user["needs_email_verification"] is False
    assert c.post("/api/v1/brands", json={"name": "Shop"}).status_code == 201
    assert c.post("/api/v1/auth/email/send").status_code == 503


@pytest.mark.tc("API-EMAIL-003", "API-EMAIL-005")
def test_signup_emails_a_code_and_the_right_code_confirms(mail):
    c, user = _signup("ev_ok")
    assert user["needs_email_verification"] is True
    assert len(mail) == 1
    assert mail[0][0] == "ev_ok@example.com"
    # until confirmed, nothing can be created
    r = c.post("/api/v1/brands", json={"name": "Shop"})
    assert r.status_code == 403
    assert "Confirm your email" in r.json()["error"]["message"]
    r = c.post("/api/v1/auth/email/verify", json={"code": _code(mail)})
    assert r.status_code == 200
    assert r.json()["needs_email_verification"] is False
    assert c.post("/api/v1/brands", json={"name": "Shop"}).status_code == 201
    assert c.get("/api/v1/users/me").json()["needs_email_verification"] is False


@pytest.mark.tc("API-EMAIL-007", "SEC-EMAIL-001")
def test_a_wrong_code_is_refused_and_five_wrong_tries_kill_the_code(mail):
    c, _ = _signup("ev_wrong")
    good = _code(mail)
    bad = "000000" if good != "000000" else "111111"
    for _ in range(5):
        assert c.post("/api/v1/auth/email/verify", json={"code": bad}).status_code == 400
    r = c.post("/api/v1/auth/email/verify", json={"code": good})
    assert r.status_code == 429  # even the right code no longer works
    _age_last_send("ev_wrong@example.com", 120)
    assert c.post("/api/v1/auth/email/send").status_code == 204  # a new code starts fresh
    assert c.post("/api/v1/auth/email/verify", json={"code": _code(mail)}).status_code == 200


@pytest.mark.tc("API-EMAIL-008", "API-EMAIL-009")
def test_the_code_expires_and_resends_wait_a_minute(mail):
    c, _ = _signup("ev_time")
    assert c.post("/api/v1/auth/email/send").status_code == 429  # just sent at sign-up
    code = _code(mail)
    with SessionLocal() as db:
        user = db.query(User).filter_by(email="ev_time@example.com").one()
        sent = db.query(OneTimeCode).filter_by(user_id=user.id).one()
        sent.sent_at = datetime.now(UTC) - timedelta(minutes=11)  # the code works for 10
        db.commit()
    r = c.post("/api/v1/auth/email/verify", json={"code": code})
    assert r.status_code == 400
    assert "expired" in r.json()["error"]["message"]


@pytest.mark.tc("API-EMAIL-005")
def test_a_code_must_be_six_digits_and_you_must_be_signed_in(mail):
    c, _ = _signup("ev_shape")
    assert c.post("/api/v1/auth/email/verify", json={"code": "12ab56"}).status_code == 422
    assert TestClient(app).post("/api/v1/auth/email/verify", json={"code": "123456"}).status_code == 401


@pytest.mark.tc("API-EMAIL-012")
def test_if_the_email_cannot_be_sent_sign_up_still_works_and_send_again_says_so(mail, monkeypatch):
    def broken(*args):
        raise MailError("the mail key or sender was rejected")

    monkeypatch.setattr("app.services.auth.send_mail", broken)
    c, user = _signup("ev_fail")
    assert user["needs_email_verification"] is True
    _age_last_send("ev_fail@example.com", 120)
    assert c.post("/api/v1/auth/email/send").status_code == 502
