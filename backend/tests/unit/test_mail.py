import sys
import types
from types import SimpleNamespace

import pytest

from app.providers import mail


class FakeHttpError(Exception):
    pass


@pytest.fixture
def http(monkeypatch):
    """A pretend httpx that records the call and answers with a chosen status."""
    calls = []
    state = {"status": 200, "raise": False}

    def post(url, timeout, **kwargs):
        if state["raise"]:
            raise FakeHttpError("down")
        calls.append({"url": url, **kwargs})
        return SimpleNamespace(status_code=state["status"])

    monkeypatch.setitem(sys.modules, "httpx", types.SimpleNamespace(post=post, HTTPError=FakeHttpError))
    return calls, state


def _settings(**over):
    base = dict(
        email_enabled=True,
        mail_from_email="shop@example.com",
        mail_from_name="AdBanao",
        mailjet_api_key="",
        mailjet_secret_key="",
        brevo_api_key="",
    )
    return SimpleNamespace(**{**base, **over})


@pytest.mark.tc("IT-MAIL-001")
def test_mailjet_gets_a_v31_message_with_basic_auth(http):
    calls, _ = http
    mail.send_mail(
        _settings(mailjet_api_key="k", mailjet_secret_key="s"),
        "rina@example.com",
        "123456 is your code",
        "Your code is 123456.",
    )
    (c,) = calls
    assert c["url"] == "https://api.mailjet.com/v3.1/send"
    assert c["auth"] == ("k", "s")
    msg = c["json"]["Messages"][0]
    assert msg["To"] == [{"Email": "rina@example.com"}]
    assert msg["From"]["Email"] == "shop@example.com"
    assert msg["Subject"].startswith("123456")
    assert "123456" in msg["TextPart"]


@pytest.mark.tc("IT-MAIL-001")
def test_brevo_is_used_when_only_its_key_is_set(http):
    calls, _ = http
    mail.send_mail(_settings(brevo_api_key="b"), "rina@example.com", "s", "t")
    assert calls[0]["url"].startswith("https://api.brevo.com")
    assert calls[0]["headers"]["api-key"] == "b"


@pytest.mark.tc("IT-MAIL-001")
def test_mailjet_wins_if_both_are_set(http):
    calls, _ = http
    mail.send_mail(_settings(mailjet_api_key="k", mailjet_secret_key="s", brevo_api_key="b"), "a@b.co", "s", "t")
    assert "mailjet" in calls[0]["url"]


@pytest.mark.tc("IT-MAIL-001")
def test_a_rejected_key_a_server_error_and_a_network_failure_are_clear_mail_errors(http):
    _calls, state = http
    s = _settings(mailjet_api_key="k", mailjet_secret_key="s")
    state["status"] = 401
    with pytest.raises(mail.MailError, match="rejected the key or the sender"):
        mail.send_mail(s, "a@b.co", "s", "t")
    state["status"] = 500
    with pytest.raises(mail.MailError, match="returned 500"):
        mail.send_mail(s, "a@b.co", "s", "t")
    state["raise"] = True
    with pytest.raises(mail.MailError, match="network problem"):
        mail.send_mail(s, "a@b.co", "s", "t")


@pytest.mark.tc("IT-MAIL-001")
def test_nothing_is_sent_when_email_is_not_set_up(http):
    calls, _ = http
    with pytest.raises(mail.MailError, match="not set up"):
        mail.send_mail(_settings(email_enabled=False), "a@b.co", "s", "t")
    assert calls == []
