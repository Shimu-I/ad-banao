"""Email confirmation by code or link, resend limits and password reset (docs/testing/api.md API-EMAIL-003..011)."""

import re
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.db.models import OneTimeCode, User, UserSession
from tests.api.conftest import PASSWORD, unique_email

SIGNUP = "/api/v1/auth/signup"
SEND = "/api/v1/auth/email/send"
VERIFY = "/api/v1/auth/email/verify"
FORGOT = "/api/v1/auth/password/forgot"
RESET = "/api/v1/auth/password/reset"
LOGIN = "/api/v1/auth/login"
NEW_PASSWORD = "green-Field-77"


def _sign_up(client, email):
    response = client.post(SIGNUP, json={"email": email, "password": PASSWORD, "display_name": "Mita"})
    assert response.status_code == 201, response.text
    return response


def _last(mail_sink, email):
    return mail_sink.messages(email)[-1]


def _code(message):
    return re.search(r"\b(\d{6})\b", message["text"]).group(1)


def _link_path(message, route):
    match = re.search(rf"https?://[^/\s]+(/[^\s]*{route}[^\s]*)", message["text"])
    assert match, message["text"]
    return match.group(1)


def _token(path):
    return path.split("token=", 1)[1]


def _user(db_session, email):
    db_session.expire_all()
    return db_session.scalar(select(User).where(User.email == email))


@pytest.mark.tc("API-EMAIL-003")
def test_code_and_link_sent_on_sign_up(anonymous, mail_sink, db_session):
    email = unique_email("code")
    _sign_up(anonymous, email)

    messages = mail_sink.messages(email)

    assert len(messages) == 1
    assert re.search(r"\b\d{6}\b", messages[0]["text"])
    assert "/api/v1/auth/email/verify-link?token=" in messages[0]["text"]
    assert _user(db_session, email).email_verified_at is None


@pytest.mark.tc("API-EMAIL-004")
def test_unverified_user_blocked_from_creating(anonymous, mail_sink):
    _sign_up(anonymous, unique_email("blocked"))

    response = anonymous.post("/api/v1/brands", json={"name": "Mita Crafts"})

    assert response.status_code == 403
    assert "Confirm your email first" in response.json()["detail"]


@pytest.mark.tc("API-EMAIL-005")
def test_verify_with_code_then_reuse_is_refused(anonymous, mail_sink, db_session):
    email = unique_email("verify")
    _sign_up(anonymous, email)
    code = _code(_last(mail_sink, email))

    first = anonymous.post(VERIFY, json={"code": code})
    again = anonymous.post(VERIFY, json={"code": code})

    assert first.status_code == 200
    assert _user(db_session, email).email_verified_at is not None
    assert again.status_code == 400


@pytest.mark.tc("API-EMAIL-006")
def test_verify_with_link_redirects_to_the_app(anonymous, new_client, mail_sink, db_session):
    email = unique_email("link")
    _sign_up(anonymous, email)
    path = _link_path(_last(mail_sink, email), "verify-link")

    response = new_client().get(path, follow_redirects=False)  # a different browser: the link alone is enough
    reused = new_client().get(path, follow_redirects=False)

    assert response.status_code == 303
    assert "verified=1" in response.headers["location"]
    assert _user(db_session, email).email_verified_at is not None
    assert reused.status_code == 303
    assert "email_link=invalid" in reused.headers["location"]


@pytest.mark.tc("API-EMAIL-007", "SEC-EMAIL-001")
def test_five_wrong_codes_then_the_right_one_needs_a_new_code(anonymous, mail_sink):
    email = unique_email("wrong")
    _sign_up(anonymous, email)
    good = _code(_last(mail_sink, email))
    bad = "000000" if good != "000000" else "111111"

    wrong = [anonymous.post(VERIFY, json={"code": bad}).status_code for _ in range(5)]
    sixth = anonymous.post(VERIFY, json={"code": good})

    assert wrong == [400] * 5
    assert sixth.status_code == 429
    assert "new code" in sixth.json()["detail"]


@pytest.mark.tc("API-EMAIL-008", "SEC-EMAIL-001")
def test_resend_within_a_minute_is_refused_with_retry_after(anonymous, mail_sink, clock):
    _sign_up(anonymous, unique_email("resend"))

    soon = anonymous.post(SEND)
    clock.shift(timedelta(seconds=61))
    later = anonymous.post(SEND)

    assert soon.status_code == 429
    assert 0 < int(soon.headers["Retry-After"]) <= 60
    assert later.status_code == 204


@pytest.mark.tc("SEC-EMAIL-001")
def test_at_most_five_emails_a_day(anonymous, mail_sink, clock):
    _sign_up(anonymous, unique_email("daily"))  # the first of five
    statuses = []
    for _ in range(5):
        clock.shift(timedelta(seconds=61))
        statuses.append(anonymous.post(SEND).status_code)

    assert statuses == [204, 204, 204, 204, 429]


@pytest.mark.tc("API-EMAIL-009")
def test_expired_code(anonymous, mail_sink, clock):
    email = unique_email("expired")
    _sign_up(anonymous, email)
    code = _code(_last(mail_sink, email))
    clock.shift(timedelta(minutes=11))

    response = anonymous.post(VERIFY, json={"code": code})

    assert response.status_code == 400
    assert "expired" in response.json()["detail"]


@pytest.mark.tc("API-EMAIL-010")
def test_password_reset_request_does_not_leak(anonymous, new_client, mail_sink):
    known = unique_email("known")
    _sign_up(new_client(), known)
    unknown = unique_email("nobody")
    before = len(mail_sink.messages(known))

    for_known = anonymous.post(FORGOT, json={"email": known})
    for_unknown = anonymous.post(FORGOT, json={"email": unknown})

    assert for_known.status_code == for_unknown.status_code == 202
    assert for_known.json()["detail"] == for_unknown.json()["detail"]
    assert len(mail_sink.messages(known)) == before + 1
    assert mail_sink.messages(unknown) == []


@pytest.mark.tc("API-EMAIL-011", "SEC-EMAIL-003")
def test_password_reset_complete_revokes_sessions_and_is_single_use(anonymous, new_client, mail_sink, db_session):
    email = unique_email("reset")
    _sign_up(anonymous, email)
    anonymous.post(FORGOT, json={"email": email})
    token = _token(_link_path(_last(mail_sink, email), "reset"))

    done = new_client().post(RESET, json={"token": token, "new_password": NEW_PASSWORD})
    reused = new_client().post(RESET, json={"token": token, "new_password": "other-Field-88"})
    user = _user(db_session, email)
    sessions = db_session.scalar(select(UserSession.id).where(UserSession.user_id == user.id))

    assert done.status_code == 204
    assert reused.status_code == 400
    assert sessions is None  # every browser was signed out
    assert anonymous.get("/api/v1/users/me").status_code == 401
    assert new_client().post(LOGIN, json={"email": email, "password": PASSWORD}).status_code == 401
    assert new_client().post(LOGIN, json={"email": email, "password": NEW_PASSWORD}).status_code == 200


@pytest.mark.tc("SEC-EMAIL-003")
def test_reset_link_expires_after_thirty_minutes(anonymous, mail_sink, clock, db_session):
    email = unique_email("late")
    _sign_up(anonymous, email)
    anonymous.post(FORGOT, json={"email": email})
    token = _token(_link_path(_last(mail_sink, email), "reset"))
    clock.shift(timedelta(minutes=31))

    response = anonymous.post(RESET, json={"token": token, "new_password": NEW_PASSWORD})

    assert response.status_code == 400
    assert db_session.scalar(select(OneTimeCode.used_at).where(OneTimeCode.purpose == "password_reset")) is None
