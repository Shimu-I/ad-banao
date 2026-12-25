"""Sign-up waits for the emailed code: no account exists until the right code is typed on the sign-up page.

Email on (mail sink). Without email set up, sign-up still creates the account at once (test_api_auth.py).
"""

import re
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.db.models import PendingSignup, User
from tests.api.conftest import PASSWORD, unique_email

SIGNUP = "/api/v1/auth/signup"
VERIFY = "/api/v1/auth/signup/verify"
RESEND = "/api/v1/auth/signup/resend"
ME = "/api/v1/users/me"


def _start(client, email, password=PASSWORD, name="Mita"):
    response = client.post(SIGNUP, json={"email": email, "password": password, "display_name": name})
    assert response.status_code == 202, response.text
    return response.json()["signup_token"]


def _codes(mail_sink, email):
    return [re.search(r"\b(\d{6})\b", message["text"]).group(1) for message in mail_sink.messages(email)]


def _user(db_session, email):
    db_session.expire_all()
    return db_session.scalar(select(User).where(User.email == email))


@pytest.mark.tc("API-EMAIL-003")
def test_sign_up_emails_a_code_and_makes_no_account_yet(anonymous, mail_sink, db_session):
    email = unique_email("pending")

    response = anonymous.post(SIGNUP, json={"email": email, "password": PASSWORD, "display_name": "Mita"})

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "code_sent"
    assert body["email"] == email
    assert body["signup_token"]
    assert body["code_minutes"] == 10
    assert _user(db_session, email) is None
    assert anonymous.get(ME).status_code == 401  # not signed in either
    [message] = mail_sink.messages(email)
    assert re.search(r"\b\d{6}\b", message["text"])
    assert "verify-link" not in message["text"]  # the code must be typed on the app


@pytest.mark.tc("API-EMAIL-005")
def test_the_right_code_creates_a_confirmed_account_and_signs_in(anonymous, mail_sink, db_session):
    email = unique_email("made")
    token = _start(anonymous, email, name="Mita Rahman")

    response = anonymous.post(VERIFY, json={"signup_token": token, "code": _codes(mail_sink, email)[-1]})

    assert response.status_code == 201
    assert response.json()["needs_email_verification"] is False
    assert response.json()["display_name"] == "Mita Rahman"
    user = _user(db_session, email)
    assert user.email_verified_at is not None
    assert anonymous.get(ME).json()["email"] == email
    assert anonymous.post("/api/v1/brands", json={"name": "Mita Crafts"}).status_code == 201
    assert db_session.scalar(select(PendingSignup).where(PendingSignup.email == email)) is None
    again = anonymous.post(VERIFY, json={"signup_token": token, "code": _codes(mail_sink, email)[-1]})
    assert again.status_code == 404  # the attempt is used up


@pytest.mark.tc("API-EMAIL-007", "SEC-EMAIL-001")
def test_five_wrong_codes_lock_the_attempt(anonymous, mail_sink, db_session):
    email = unique_email("locked")
    token = _start(anonymous, email)
    good = _codes(mail_sink, email)[-1]
    bad = "000000" if good != "000000" else "111111"

    wrong = [anonymous.post(VERIFY, json={"signup_token": token, "code": bad}).status_code for _ in range(5)]
    sixth = anonymous.post(VERIFY, json={"signup_token": token, "code": good})

    assert wrong == [400] * 5
    assert sixth.status_code == 429
    assert _user(db_session, email) is None


@pytest.mark.tc("API-EMAIL-009")
def test_an_expired_code_is_refused_and_a_new_one_works(anonymous, mail_sink, clock, db_session):
    email = unique_email("late")
    token = _start(anonymous, email)
    old = _codes(mail_sink, email)[-1]
    clock.shift(timedelta(minutes=11))

    expired = anonymous.post(VERIFY, json={"signup_token": token, "code": old})
    resent = anonymous.post(RESEND, json={"signup_token": token})
    new = _codes(mail_sink, email)[-1]
    done = anonymous.post(VERIFY, json={"signup_token": token, "code": new})

    assert expired.status_code == 400
    assert "expired" in expired.json()["error"]["message"]
    assert resent.status_code == 204
    assert done.status_code == 201
    assert _user(db_session, email).email_verified_at is not None


@pytest.mark.tc("API-EMAIL-008", "SEC-EMAIL-001")
def test_resend_waits_a_minute_and_five_codes_a_day(anonymous, new_client, mail_sink, clock):
    email = unique_email("limits")
    token = _start(anonymous, email)

    soon = anonymous.post(RESEND, json={"signup_token": token})
    retyped = new_client().post(SIGNUP, json={"email": email, "password": PASSWORD, "display_name": "Mita"})
    statuses = []
    for _ in range(5):
        clock.shift(timedelta(seconds=61))
        statuses.append(anonymous.post(RESEND, json={"signup_token": token}).status_code)

    assert soon.status_code == 429
    assert 0 < int(soon.headers["Retry-After"]) <= 60
    assert retyped.status_code == 429  # filling in the form again is not a way round the limit
    assert statuses == [204, 204, 204, 204, 429]
    assert len(mail_sink.messages(email)) == 5


@pytest.mark.tc("SEC-EMAIL-001")
def test_a_code_works_only_for_the_attempt_it_was_sent_for(anonymous, new_client, mail_sink, clock, db_session):
    """Someone who starts a sign-up with your address cannot finish it with the code sent for your own attempt,
    nor change your attempt's password."""
    email = unique_email("victim")
    victims_token = _start(anonymous, email, password="victim-Pass-42")
    victims_code = _codes(mail_sink, email)[-1]
    clock.shift(timedelta(seconds=61))
    stranger = new_client()
    strangers_token = _start(stranger, email, password="stranger-Pass-42")

    stolen = stranger.post(VERIFY, json={"signup_token": strangers_token, "code": victims_code})
    done = anonymous.post(VERIFY, json={"signup_token": victims_token, "code": victims_code})

    assert stolen.status_code == 400
    assert done.status_code == 201
    login = new_client().post("/api/v1/auth/login", json={"email": email, "password": "victim-Pass-42"})
    assert login.status_code == 200
    assert (
        new_client().post("/api/v1/auth/login", json={"email": email, "password": "stranger-Pass-42"}).status_code
        == 401
    )
    assert stranger.post(VERIFY, json={"signup_token": strangers_token, "code": victims_code}).status_code == 404


def test_an_unknown_or_old_attempt_says_to_start_again(anonymous, mail_sink, clock):
    email = unique_email("gone")
    token = _start(anonymous, email)
    code = _codes(mail_sink, email)[-1]

    unknown = anonymous.post(VERIFY, json={"signup_token": "not-a-real-token", "code": "123456"})
    clock.shift(timedelta(days=1, minutes=1))
    old = anonymous.post(VERIFY, json={"signup_token": token, "code": code})
    resend_old = anonymous.post(RESEND, json={"signup_token": token})

    assert unknown.status_code == 404
    assert old.status_code == 404
    assert resend_old.status_code == 404
    assert "Fill in the form again" in old.json()["error"]["message"]


def test_an_address_that_already_has_an_account_is_refused_before_any_email(anonymous, new_client, mail_sink):
    email = unique_email("taken")
    token = _start(anonymous, email)
    assert anonymous.post(VERIFY, json={"signup_token": token, "code": _codes(mail_sink, email)[-1]}).status_code == 201

    again = new_client().post(SIGNUP, json={"email": email, "password": PASSWORD, "display_name": "Mita"})

    assert again.status_code == 409
    assert len(mail_sink.messages(email)) == 1


def test_when_the_email_cannot_be_sent_nothing_is_kept(anonymous, mail_sink, monkeypatch, db_session):
    from app.providers.mail import MailError

    def broken(*_args, **_kwargs):
        raise MailError("down")

    monkeypatch.setattr("app.services.auth.send_mail", broken)
    email = unique_email("nomail")

    response = anonymous.post(SIGNUP, json={"email": email, "password": PASSWORD, "display_name": "Mita"})

    assert response.status_code == 502
    db_session.expire_all()
    assert db_session.scalar(select(PendingSignup).where(PendingSignup.email == email)) is None
    assert _user(db_session, email) is None


def test_the_code_must_be_six_digits(anonymous, mail_sink):
    token = _start(anonymous, unique_email("shape"))

    assert anonymous.post(VERIFY, json={"signup_token": token, "code": "12ab56"}).status_code == 422
    assert anonymous.post(VERIFY, json={"code": "123456"}).status_code == 422


def test_the_code_email_has_a_text_and_an_html_version_and_no_links(anonymous, mail_sink):
    email = unique_email("html")
    _start(anonymous, email)

    [message] = mail_sink.messages(email)
    code = _codes(mail_sink, email)[-1]

    assert message["subject"] == f"AdBanao sign-up code: {code}"
    assert code in message["text"]
    assert "AdBanao" in message["html"]
    assert code in message["html"]
    for part in (message["text"], message["html"]):
        assert "<a " not in part
        assert "http://" not in part
        assert "/verify-link" not in part
