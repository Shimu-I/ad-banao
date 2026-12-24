"""Sends email. Only this module talks to a mail service.

Every way here is free:

* a Google Apps Script deployed from the sender's own Gmail, called over HTTPS (works on Render's free plan, which
  blocks outgoing SMTP ports 25, 465 and 587 since September 2025);
* plain SMTP, by default Gmail with an app password (for your own computer, or a host that allows SMTP);
* Mailjet's or Brevo's web API, kept for sites already set up with them;
* MAIL_SINK=file, which keeps each message as a JSON file, for tests.
"""

import json
import re
import smtplib
import ssl
from collections.abc import Callable
from datetime import UTC, datetime
from email.message import EmailMessage
from http import HTTPStatus
from pathlib import Path
from typing import Any

from app.core.config import Settings

SINK_SUFFIX = ".json"
SMTP_TLS_PORT = 465  # TLS from the start; any other port upgrades with STARTTLS
# The deployment id in an Apps Script web-app URL (https://script.google.com/macros/s/<id>/exec).
_SCRIPT_ID = re.compile(r"^https://script\.google\.com/macros/s/([A-Za-z0-9_-]{10,200})/exec/?$")


class MailError(Exception):
    """The email could not be sent. The message is safe to log."""


def _post(
    url: str,
    to_error: str,
    *,
    json: dict[str, Any],
    auth: tuple[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> None:
    options: dict[str, Any] = {"json": json}
    if auth is not None:
        options["auth"] = auth
    if headers is not None:
        options["headers"] = headers
    try:
        import httpx
    except ImportError as exc:  # pragma: no cover
        raise MailError("the httpx package is not installed") from exc
    try:
        response = httpx.post(url, timeout=20.0, **options)
    except httpx.HTTPError as exc:
        raise MailError(f"network problem ({type(exc).__name__})") from exc
    if response.status_code in (401, 403):
        raise MailError(f"{to_error} rejected the key or the sender address")
    if response.status_code >= HTTPStatus.BAD_REQUEST:
        raise MailError(f"{to_error} returned {response.status_code}")


def _send_mailjet(settings: Settings, to: str, subject: str, text: str, html: str) -> None:
    body = {
        "Messages": [
            {
                "From": {"Email": settings.mail_from_email, "Name": settings.mail_from_name},
                "To": [{"Email": to}],
                "Subject": subject,
                "TextPart": text,
                **({"HTMLPart": html} if html else {}),
            }
        ]
    }
    _post(
        "https://api.mailjet.com/v3.1/send",
        "Mailjet",
        auth=(settings.mailjet_api_key, settings.mailjet_secret_key),
        json=body,
    )


def _send_brevo(settings: Settings, to: str, subject: str, text: str, html: str) -> None:
    body = {
        "sender": {"name": settings.mail_from_name, "email": settings.mail_from_email},
        "to": [{"email": to}],
        "subject": subject,
        "textContent": text,
        **({"htmlContent": html} if html else {}),
    }
    _post(
        "https://api.brevo.com/v3/smtp/email",
        "Brevo",
        headers={"api-key": settings.brevo_api_key, "accept": "application/json"},
        json=body,
    )


def _send_gmail_script(settings: Settings, to: str, subject: str, text: str, html: str) -> None:
    """POST the message to the Apps Script web app (docs/mail/gmail-apps-script.md), which sends it from that Gmail.

    Google answers a script POST with a redirect to the script's output, so redirects are followed. The script answers
    {"ok": true} when Gmail took the message; anything else is an error.
    """
    try:
        import httpx
    except ImportError as exc:  # pragma: no cover
        raise MailError("the httpx package is not installed") from exc
    match = _SCRIPT_ID.match(settings.gmail_script_url.strip())
    if not match:
        raise MailError("GMAIL_SCRIPT_URL must look like https://script.google.com/macros/s/<id>/exec")
    url = f"https://script.google.com/macros/s/{match.group(1)}/exec"  # only Google's own address, never another
    body = {
        "secret": settings.gmail_script_secret,
        "to": to,
        "subject": subject,
        "text": text,
        "html": html,
        "name": settings.mail_from_name,
    }
    try:
        response = httpx.post(url, json=body, timeout=30.0, follow_redirects=True)
    except httpx.HTTPError as exc:
        raise MailError(f"network problem ({type(exc).__name__})") from exc
    if response.status_code >= HTTPStatus.BAD_REQUEST:
        raise MailError(f"the Gmail script returned {response.status_code}")
    try:
        answer = response.json()
    except ValueError:
        raise MailError("the Gmail script did not answer with JSON (check the deployment URL and access)") from None
    if not isinstance(answer, dict) or answer.get("ok") is not True:
        reason = answer.get("error") if isinstance(answer, dict) else None
        raise MailError(f"the Gmail script refused the message ({str(reason or 'no reason given')[:120]})")


def _send_smtp(settings: Settings, to: str, subject: str, text: str, html: str) -> None:
    """Send over SMTP: port 465 uses TLS from the start, any other port upgrades with STARTTLS."""
    sender = settings.mail_from_email or settings.smtp_username
    message = EmailMessage()
    message["From"] = f"{settings.mail_from_name} <{sender}>" if settings.mail_from_name else sender
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    if html:
        message.add_alternative(html, subtype="html")
    context = ssl.create_default_context()
    try:
        if settings.smtp_port == SMTP_TLS_PORT:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20, context=context) as server:
                server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(message)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as server:
                server.starttls(context=context)
                server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(message)
    except smtplib.SMTPAuthenticationError as exc:
        raise MailError("the SMTP server rejected the username or app password") from exc
    except (smtplib.SMTPException, OSError) as exc:
        # OSError covers a blocked port ("Network is unreachable", a timeout), as on Render's free plan.
        raise MailError(f"SMTP problem ({type(exc).__name__})") from exc


Sender = Callable[[Settings, str, str, str, str], None]


def _senders(settings: Settings) -> list[tuple[str, Sender]]:
    """Every configured way to send, in the order they are tried: Apps Script, SMTP, Mailjet, Brevo."""
    ways: list[tuple[str, Sender]] = []
    if getattr(settings, "gmail_script_url", "") and getattr(settings, "gmail_script_secret", ""):
        ways.append(("Gmail script", _send_gmail_script))
    if getattr(settings, "smtp_username", "") and getattr(settings, "smtp_password", ""):
        ways.append(("SMTP", _send_smtp))
    if settings.mail_from_email and settings.mailjet_api_key and settings.mailjet_secret_key:
        ways.append(("Mailjet", _send_mailjet))
    if settings.mail_from_email and settings.brevo_api_key:
        ways.append(("Brevo", _send_brevo))
    return ways


def send_mail(settings: Settings, to: str, subject: str, text: str, html: str = "") -> None:
    """Send one email (plain text, plus an HTML version when given), trying each configured way until one works.

    A used-up free daily allowance (or an outage) on one falls back to the next. Raises MailError only when every
    way failed.
    """
    if getattr(settings, "mail_sink", ""):  # getattr: callers may pass a settings stand-in without the sink fields
        return _write_to_sink(settings, to, subject, text, html)
    ways = _senders(settings)
    if not settings.email_enabled or not ways:
        raise MailError("email is not set up on this server")
    problems = []
    for name, send in ways:
        try:
            send(settings, to, subject, text, html)
        except MailError as exc:
            problems.append(f"{name}: {exc}")
        else:
            return None
    raise MailError("; ".join(problems))


def _write_to_sink(settings: Settings, to: str, subject: str, text: str, html: str = "") -> None:
    """MAIL_SINK=file: keep the message as a numbered JSON file instead of sending it."""
    if settings.mail_sink != "file":
        raise MailError(f"MAIL_SINK must be 'file' or empty, not {settings.mail_sink!r}")
    folder = Path(settings.mail_sink_dir)
    folder.mkdir(parents=True, exist_ok=True)
    # Numbered rather than timestamped: a frozen test clock would give every message the same time.
    number = len(list(folder.glob(f"*{SINK_SUFFIX}"))) + 1
    message = {"to": to.strip().lower(), "subject": subject, "text": text, "sent_at": datetime.now(UTC).isoformat()}
    if html:
        message["html"] = html
    (folder / f"{number:08d}{SINK_SUFFIX}").write_text(json.dumps(message, ensure_ascii=False), encoding="utf-8")


def sink_messages(settings: Settings, to: str) -> list[dict[str, str]]:
    """Messages in the mail sink for one address, oldest first."""
    folder = Path(settings.mail_sink_dir)
    if not folder.is_dir():
        return []
    address = to.strip().lower()
    messages = (json.loads(path.read_text(encoding="utf-8")) for path in sorted(folder.glob(f"*{SINK_SUFFIX}")))
    return [message for message in messages if message.get("to") == address]
