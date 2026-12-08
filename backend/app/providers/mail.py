"""Sends email through Gmail (free, app password) or Brevo's web API (free plan). Only this module talks to a mail service."""

import smtplib
from email.message import EmailMessage


class MailError(Exception):
    """The email could not be sent. The message is safe to log."""


def _send_gmail(settings, to: str, subject: str, text: str) -> None:
    message = EmailMessage()
    message["From"] = f"{settings.mail_from_name} <{settings.gmail_address}>"
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
            server.login(settings.gmail_address, settings.gmail_app_password.replace(" ", ""))
            server.send_message(message)
    except smtplib.SMTPAuthenticationError as exc:
        raise MailError("Gmail refused the address or app password") from exc
    except (smtplib.SMTPException, OSError) as exc:
        raise MailError(f"Gmail problem ({type(exc).__name__})") from exc


def send_mail(settings, to: str, subject: str, text: str) -> None:
    if not settings.email_enabled:
        raise MailError("email is not set up on this server")
    if settings.gmail_address and settings.gmail_app_password:
        return _send_gmail(settings, to, subject, text)
    try:
        import httpx
    except ImportError as exc:  # pragma: no cover
        raise MailError("the httpx package is not installed") from exc
    body = {
        "sender": {"name": settings.mail_from_name, "email": settings.mail_from_email},
        "to": [{"email": to}],
        "subject": subject,
        "textContent": text,
    }
    try:
        response = httpx.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={"api-key": settings.brevo_api_key, "accept": "application/json"},
            json=body,
            timeout=20.0,
        )
    except httpx.HTTPError as exc:
        raise MailError(f"network problem ({type(exc).__name__})") from exc
    if response.status_code in (401, 403):
        raise MailError("the mail key or sender was rejected")
    if response.status_code >= 400:
        raise MailError(f"the mail service returned {response.status_code}")
