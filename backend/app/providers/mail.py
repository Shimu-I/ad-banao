"""Sends email through Mailjet's or Brevo's web API (both have a free plan). Only this module talks to a mail service.

It must stay a web (HTTPS) API: Render's free plan blocks outgoing SMTP ports, so Gmail/SMTP cannot work there.
"""

import json
from datetime import UTC, datetime
from http import HTTPStatus
from pathlib import Path
from typing import Any

from app.core.config import Settings

SINK_SUFFIX = ".json"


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


def _send_mailjet(settings: Settings, to: str, subject: str, text: str) -> None:
    body = {
        "Messages": [
            {
                "From": {"Email": settings.mail_from_email, "Name": settings.mail_from_name},
                "To": [{"Email": to}],
                "Subject": subject,
                "TextPart": text,
            }
        ]
    }
    _post(
        "https://api.mailjet.com/v3.1/send",
        "Mailjet",
        auth=(settings.mailjet_api_key, settings.mailjet_secret_key),
        json=body,
    )


def _send_brevo(settings: Settings, to: str, subject: str, text: str) -> None:
    body = {
        "sender": {"name": settings.mail_from_name, "email": settings.mail_from_email},
        "to": [{"email": to}],
        "subject": subject,
        "textContent": text,
    }
    _post(
        "https://api.brevo.com/v3/smtp/email",
        "Brevo",
        headers={"api-key": settings.brevo_api_key, "accept": "application/json"},
        json=body,
    )


def send_mail(settings: Settings, to: str, subject: str, text: str) -> None:
    """Send one plain-text email through the configured provider (Brevo or Mailjet)."""
    if getattr(settings, "mail_sink", ""):  # getattr: callers may pass a settings stand-in without the sink fields
        return _write_to_sink(settings, to, subject, text)
    if not settings.email_enabled:
        raise MailError("email is not set up on this server")
    if settings.mailjet_api_key and settings.mailjet_secret_key:
        return _send_mailjet(settings, to, subject, text)
    return _send_brevo(settings, to, subject, text)


def _write_to_sink(settings: Settings, to: str, subject: str, text: str) -> None:
    """MAIL_SINK=file: keep the message as a numbered JSON file instead of sending it."""
    if settings.mail_sink != "file":
        raise MailError(f"MAIL_SINK must be 'file' or empty, not {settings.mail_sink!r}")
    folder = Path(settings.mail_sink_dir)
    folder.mkdir(parents=True, exist_ok=True)
    # Numbered rather than timestamped: a frozen test clock would give every message the same time.
    number = len(list(folder.glob(f"*{SINK_SUFFIX}"))) + 1
    message = {"to": to.strip().lower(), "subject": subject, "text": text, "sent_at": datetime.now(UTC).isoformat()}
    (folder / f"{number:08d}{SINK_SUFFIX}").write_text(json.dumps(message, ensure_ascii=False), encoding="utf-8")


def sink_messages(settings: Settings, to: str) -> list[dict[str, str]]:
    """Messages in the mail sink for one address, oldest first."""
    folder = Path(settings.mail_sink_dir)
    if not folder.is_dir():
        return []
    address = to.strip().lower()
    messages = (json.loads(path.read_text(encoding="utf-8")) for path in sorted(folder.glob(f"*{SINK_SUFFIX}")))
    return [message for message in messages if message.get("to") == address]
