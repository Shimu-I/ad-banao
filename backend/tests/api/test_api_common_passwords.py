"""Passwords from the list of the most common ones are refused (docs/testing/security.md: SEC-AUTHN-004; P3-18)."""

import socket

import pytest
from sqlalchemy import select

from app.db.models import User
from app.providers.common_passwords import common_passwords
from tests.api.conftest import PASSWORD, unique_email

SIGNUP = "/api/v1/auth/signup"
CHANGE = "/api/v1/users/me/password"
RESET = "/api/v1/auth/password/reset"


def _refused(response):
    assert response.status_code == 422, response.text
    assert "most common" in response.text


@pytest.mark.tc("SEC-AUTHN-004")
@pytest.mark.parametrize("password", ["password1", "qwertyuiop", "iloveyou1", "PassWord1"])
def test_signing_up_with_a_common_password_is_refused(anonymous, db_session, password):
    email = unique_email("common")

    _refused(anonymous.post(SIGNUP, json={"email": email, "password": password, "display_name": "Rina"}))

    assert db_session.scalar(select(User).where(User.email == email)) is None


@pytest.mark.tc("SEC-AUTHN-004")
def test_the_list_is_local_and_holds_the_ten_thousand_most_common(monkeypatch):
    def no_network(*_args, **_kwargs):
        raise AssertionError("the common password list must not need the network")

    monkeypatch.setattr(socket, "socket", no_network)
    common_passwords.cache_clear()

    listed = common_passwords()

    assert len(listed) >= 10_000
    assert {"password", "123456", "qwerty", "password1"} <= listed
    assert PASSWORD.lower() not in listed


@pytest.mark.tc("SEC-AUTHN-004")
def test_a_common_password_cannot_be_chosen_later_either(user_a, anonymous):
    _refused(user_a.client.post(CHANGE, json={"current_password": PASSWORD, "new_password": "password1"}))
    _refused(anonymous.post(RESET, json={"token": "x" * 40, "new_password": "password1"}))
