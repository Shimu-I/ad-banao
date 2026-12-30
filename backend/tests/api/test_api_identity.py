"""The identity split seen through the API: sessions that go idle, and one account per mailbox (P3-02)."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.db.models import AdminFactor, User, UserCredential, UserSession
from tests.api.conftest import ADMIN_EMAIL

SIGNUP = "/api/v1/auth/signup"
ME = "/api/v1/users/me"


def _signup_body(email):
    return {"email": email, "password": "blue-River-42", "display_name": "Rina", "confirm_email_domain": True}


@pytest.mark.tc("SEC-SESS-005")
def test_a_session_ends_after_seven_idle_days(clock, anonymous):
    assert anonymous.post(SIGNUP, json=_signup_body("idle@example.com")).status_code == 201
    clock.shift(timedelta(days=6))
    assert anonymous.get(ME).status_code == 200  # starts the seven days again
    clock.shift(timedelta(days=7))

    response = anonymous.get(ME)

    assert response.status_code == 401
    assert "expired" in response.json()["error"]["message"]


@pytest.mark.tc("SEC-SESS-005")
def test_a_session_in_daily_use_ends_after_fourteen_days(clock, anonymous):
    anonymous.post(SIGNUP, json=_signup_body("daily@example.com"))
    for _ in range(13):
        clock.shift(timedelta(days=1))
        assert anonymous.get(ME).status_code == 200
    clock.shift(timedelta(days=1))

    assert anonymous.get(ME).status_code == 401


@pytest.mark.tc("SEC-SESS-003")
def test_a_session_remembers_the_browser_but_not_the_address(anonymous, db_session):
    anonymous.headers["User-Agent"] = "Firefox on a phone"
    anonymous.post(SIGNUP, json=_signup_body("agent@example.com"))

    session = db_session.scalar(select(UserSession).join(User).where(User.email == "agent@example.com"))

    assert session.user_agent == "Firefox on a phone"
    assert len(session.ip_hash) == 64


@pytest.mark.tc("SEC-AUTHN-001")
def test_password_and_secret_word_are_kept_in_their_own_tables(admin, db_session):
    user_id = db_session.scalar(select(User.id).where(User.email == ADMIN_EMAIL))

    assert db_session.get(UserCredential, user_id).password_hash.startswith("scrypt$")
    assert db_session.get(AdminFactor, (user_id, "secret_word")).secret_hash.startswith("scrypt$")


@pytest.mark.tc("UT-EMAIL-010")
def test_another_spelling_of_the_same_gmail_mailbox_cannot_sign_up_again(anonymous, new_client):
    assert anonymous.post(SIGNUP, json=_signup_body("rina.k@gmail.com")).status_code == 201

    again = new_client().post(SIGNUP, json=_signup_body("RinaK+shop@googlemail.com"))
    other = new_client().post(SIGNUP, json=_signup_body("rina.k@example.com"))

    assert again.status_code == 409
    assert "already exists" in again.json()["error"]["message"]
    assert other.status_code == 201
