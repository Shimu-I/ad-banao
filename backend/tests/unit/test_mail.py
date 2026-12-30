import sys
import types
from types import SimpleNamespace
from typing import ClassVar

import pytest

from app.core.config import MailSettings, Settings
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
    flat = {**base, **over}
    enabled = flat.pop("email_enabled")
    # The settings shape the mail module reads: email_enabled and the mail group, every field at its default.
    group = MailSettings.model_construct().model_dump() | {Settings.FLAT_NAMES[k][1]: v for k, v in flat.items()}
    return SimpleNamespace(email_enabled=enabled, mail=SimpleNamespace(**group))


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


SCRIPT_URL = "https://script.google.com/macros/s/AKfycbxExampleDeploymentId123/exec"


@pytest.fixture
def script(monkeypatch):
    """A pretend httpx for the Gmail Apps Script: records the call and answers with a chosen JSON body."""
    calls = []
    state = {"status": 200, "json": {"ok": True}, "raise": False}

    def post(url, timeout, **kwargs):
        if state["raise"]:
            raise FakeHttpError("down")
        calls.append({"url": url, **kwargs})

        def body():
            if isinstance(state["json"], Exception):
                raise state["json"]
            return state["json"]

        return SimpleNamespace(status_code=state["status"], json=body)

    monkeypatch.setitem(sys.modules, "httpx", types.SimpleNamespace(post=post, HTTPError=FakeHttpError))
    return calls, state


def _gmail(**over):
    return _settings(gmail_script_url=SCRIPT_URL, gmail_script_secret="shh", **over)


@pytest.mark.tc("IT-MAIL-001")
def test_the_gmail_script_gets_the_secret_and_the_message(script):
    calls, _ = script
    mail.send_mail(_gmail(), "rina@example.com", "123456 is your code", "Your code is 123456.")
    (c,) = calls
    assert c["url"] == SCRIPT_URL
    assert c["follow_redirects"] is True
    assert c["json"]["secret"] == "shh"
    assert c["json"]["to"] == "rina@example.com"
    assert "123456" in c["json"]["text"]


@pytest.mark.tc("IT-MAIL-001")
def test_the_gmail_script_url_must_be_googles_own_address(script):
    calls, _ = script
    bad = _settings(
        gmail_script_url="https://evil.example/macros/s/AKfycbxExampleDeploymentId123/exec", gmail_script_secret="x"
    )
    with pytest.raises(mail.MailError, match="GMAIL_SCRIPT_URL"):
        mail.send_mail(bad, "a@b.co", "s", "t")
    assert calls == []


@pytest.mark.tc("IT-MAIL-001")
def test_gmail_script_problems_are_clear_mail_errors(script):
    _calls, state = script
    s = _gmail()
    state["json"] = {"ok": False, "error": "wrong secret"}
    with pytest.raises(mail.MailError, match="wrong secret"):
        mail.send_mail(s, "a@b.co", "s", "t")
    state["json"] = ValueError("not json")  # Google's sign-in page instead of the script's answer
    with pytest.raises(mail.MailError, match="did not answer with JSON"):
        mail.send_mail(s, "a@b.co", "s", "t")
    state["status"] = 500
    with pytest.raises(mail.MailError, match="returned 500"):
        mail.send_mail(s, "a@b.co", "s", "t")
    state["raise"] = True
    with pytest.raises(mail.MailError, match="network problem"):
        mail.send_mail(s, "a@b.co", "s", "t")


@pytest.mark.tc("IT-MAIL-001")
def test_when_one_way_fails_the_next_configured_way_is_tried(monkeypatch):
    calls = []

    def post(url, timeout, **kwargs):
        calls.append(url)
        if "script.google.com" in url:  # Gmail's daily limit is used up
            return SimpleNamespace(status_code=200, json=lambda: {"ok": False, "error": "too many emails"})
        return SimpleNamespace(status_code=201, json=lambda: {})

    monkeypatch.setitem(sys.modules, "httpx", types.SimpleNamespace(post=post, HTTPError=FakeHttpError))
    mail.send_mail(_gmail(brevo_api_key="b"), "a@b.co", "s", "t")
    assert [u.split("/")[2] for u in calls] == ["script.google.com", "api.brevo.com"]


@pytest.mark.tc("IT-MAIL-001")
def test_when_every_way_fails_the_error_names_each_one(script):
    _calls, state = script
    state["json"] = {"ok": False, "error": "quota"}
    state["status"] = 200
    s = _gmail()
    with pytest.raises(mail.MailError, match="Gmail script: "):
        mail.send_mail(s, "a@b.co", "s", "t")


class FakeSmtp:
    """A pretend smtplib.SMTP that records what it was told."""

    log: ClassVar[list] = []
    fail_login = False

    def __init__(self, host, port, timeout=None, context=None):
        self.log.append(("connect", host, port))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def starttls(self, context=None):
        self.log.append(("starttls",))

    def login(self, user, password):
        if self.fail_login:
            import smtplib

            raise smtplib.SMTPAuthenticationError(535, b"bad")
        self.log.append(("login", user, password))

    def send_message(self, message):
        self.log.append(
            ("send", message["To"], message["Subject"], message["From"], message.get_body(("plain",)).get_content())
        )


@pytest.fixture
def smtp(monkeypatch):
    FakeSmtp.log = []
    FakeSmtp.fail_login = False
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSmtp)
    monkeypatch.setattr(mail.smtplib, "SMTP_SSL", FakeSmtp)
    return FakeSmtp


def _smtp_settings(**over):
    base = dict(
        smtp_host="smtp.gmail.com", smtp_port=587, smtp_username="me@gmail.com", smtp_password="app-pass",
        mail_from_email="",
    )  # fmt: skip
    return _settings(**{**base, **over})


@pytest.mark.tc("IT-MAIL-001")
def test_smtp_logs_in_with_starttls_and_sends_from_the_gmail_address(smtp):
    mail.send_mail(_smtp_settings(), "rina@example.com", "123456 is your code", "Your code is 123456.")
    assert smtp.log[0] == ("connect", "smtp.gmail.com", 587)
    assert smtp.log[1:3] == [("starttls",), ("login", "me@gmail.com", "app-pass")]
    _kind, to, subject, sender, text = smtp.log[3]
    assert (to, subject) == ("rina@example.com", "123456 is your code")
    assert "me@gmail.com" in sender
    assert "123456" in text


@pytest.mark.tc("IT-MAIL-001")
def test_smtp_on_port_465_uses_tls_from_the_start(smtp):
    mail.send_mail(_smtp_settings(smtp_port=465), "a@b.co", "s", "t")
    assert ("starttls",) not in smtp.log


@pytest.mark.tc("IT-MAIL-001")
def test_smtp_problems_are_clear_mail_errors(smtp, monkeypatch):
    smtp.fail_login = True
    with pytest.raises(mail.MailError, match="username or app password"):
        mail.send_mail(_smtp_settings(), "a@b.co", "s", "t")

    def blocked(*_args, **_kwargs):
        raise OSError(101, "Network is unreachable")  # what a host that blocks SMTP ports gives

    monkeypatch.setattr(mail.smtplib, "SMTP", blocked)
    with pytest.raises(mail.MailError, match="SMTP problem"):
        mail.send_mail(_smtp_settings(), "a@b.co", "s", "t")


@pytest.mark.tc("IT-MAIL-001")
def test_the_html_version_travels_with_every_way_of_sending(script, smtp):
    calls, _ = script
    mail.send_mail(_gmail(), "a@b.co", "s", "plain", "<b>fancy</b>")
    assert calls[0]["json"]["html"] == "<b>fancy</b>"
    mail.send_mail(_settings(mailjet_api_key="k", mailjet_secret_key="s"), "a@b.co", "s", "plain", "<b>fancy</b>")
    assert calls[1]["json"]["Messages"][0]["HTMLPart"] == "<b>fancy</b>"
    mail.send_mail(_settings(brevo_api_key="b"), "a@b.co", "s", "plain", "<b>fancy</b>")
    assert calls[2]["json"]["htmlContent"] == "<b>fancy</b>"
    mail.send_mail(_smtp_settings(), "a@b.co", "s", "plain", "<b>fancy</b>")
    assert smtp.log[-1][-1].startswith("plain")  # the plain text stays the first part of the message
