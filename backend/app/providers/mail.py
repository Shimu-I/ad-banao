"""Sends email through Brevo's web API (free plan). Only this module talks to the mail service.

It must stay a web (HTTPS) API: Render's free plan blocks outgoing SMTP ports, so Gmail/SMTP cannot work there."""


class MailError(Exception):
    """The email could not be sent. The message is safe to log."""


def send_mail(settings, to: str, subject: str, text: str) -> None:
    if not settings.email_enabled:
        raise MailError("email is not set up on this server")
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
