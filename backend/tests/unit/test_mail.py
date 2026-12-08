import smtplib
from types import SimpleNamespace

import pytest

from app.providers import mail


def _settings(**over):
    base = dict(email_enabled=True, gmail_address="shop@gmail.com", gmail_app_password="abcd efgh ijkl mnop", mail_from_name="AdBanao", brevo_api_key="", mail_from_email="")
    return SimpleNamespace(**{**base, **over})


class FakeSMTP:
    sent = []
    login_args = None
    fail_login = False

    def __init__(self, host, port, timeout):
        self.host, self.port = host, port

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def login(self, user, password):
        if FakeSMTP.fail_login:
            raise smtplib.SMTPAuthenticationError(535, b"bad")
        FakeSMTP.login_args = (user, password)

    def send_message(self, message):
        FakeSMTP.sent.append(message)


@pytest.fixture(autouse=True)
def fake(monkeypatch):
    FakeSMTP.sent, FakeSMTP.login_args, FakeSMTP.fail_login = [], None, False
    monkeypatch.setattr(mail.smtplib, "SMTP_SSL", FakeSMTP)


def test_gmail_sends_the_message_and_ignores_spaces_in_the_app_password():
    mail.send_mail(_settings(), "rina@example.com", "123456 is your AdBanao code", "Your code is 123456.")
    assert FakeSMTP.login_args == ("shop@gmail.com", "abcdefghijklmnop")
    (m,) = FakeSMTP.sent
    assert m["To"] == "rina@example.com" and m["Subject"].startswith("123456") and "123456" in m.get_content()
    assert "shop@gmail.com" in m["From"]


def test_a_rejected_app_password_becomes_a_clear_mail_error():
    FakeSMTP.fail_login = True
    with pytest.raises(mail.MailError, match="app password"):
        mail.send_mail(_settings(), "a@b.co", "s", "t")


def test_nothing_is_sent_when_email_is_not_set_up():
    with pytest.raises(mail.MailError, match="not set up"):
        mail.send_mail(_settings(email_enabled=False), "a@b.co", "s", "t")
    assert FakeSMTP.sent == []
