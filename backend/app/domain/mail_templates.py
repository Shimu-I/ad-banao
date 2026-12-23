# ruff: noqa: E501  (the HTML template below is one long line per table row, as mail apps want it)
"""The words and layout of the emails the app sends. Pure: no network, no settings.

Every email goes out as plain text plus a small HTML version. The logo mark (the green square with a white "a.") is
drawn with a coloured table cell and text, not a picture: Gmail and most mail apps hide remote pictures until the reader
presses "Display images", and never ask at all for mail in Spam, which left an empty box where the logo should be. A
drawn mark shows everywhere, with nothing to fetch. The sign-up code email carries no links: a message with only a code and no links is what spam
filters trust most. The password reset email has to carry one (the button), and also prints it in full as text.
"""

from html import escape

BRAND = "AdBanao"
GREEN = "#1b4d34"

# The logo mark as table cells: the same green rounded square with a white "a." as frontend/assets/img/email-logo.png.
# bgcolor is for mail apps that drop CSS backgrounds; the font stack matches the site's bold sans-serif.
LOGO_MARK = (
    f'<table role="presentation" cellpadding="0" cellspacing="0" aria-label="{BRAND} logo"><tr>'
    f'<td width="40" height="40" align="center" valign="middle" bgcolor="{GREEN}" '
    f'style="width:40px;height:40px;background:{GREEN};border-radius:10px;'
    'font:700 24px/40px Arial,Helvetica,sans-serif;color:#ffffff;text-align:center;mso-line-height-rule:exactly">'
    "a.</td></tr></table>"
)


def _wrap(subject: str, preheader: str, rows: str) -> str:
    """The shared page of every email: the hidden preview line, the card, the logo and the word mark, then the rows."""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(subject)}</title></head>
<body style="margin:0;padding:0;background:#f4f1e8">
<div style="display:none;max-height:0;overflow:hidden">{escape(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f1e8"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:480px;background:#ffffff;border-radius:14px;border:1px solid #e3dccb">
<tr><td style="padding:24px 28px 8px">
<table role="presentation" cellpadding="0" cellspacing="0"><tr>
<td style="padding-right:10px">{LOGO_MARK}</td>
<td style="font:700 22px/1 Georgia,'Times New Roman',serif;color:{GREEN}">{BRAND}</td>
</tr></table></td></tr>
{rows}
</table>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:480px"><tr><td align="center" style="padding:14px 12px;font:12px/1.5 Arial,Helvetica,sans-serif;color:#8a948d">{BRAND} &middot; Smarter ads for Bangladeshi businesses</td></tr></table>
</td></tr></table></body></html>"""


def signup_code_email(code: str, minutes: int) -> tuple[str, str, str]:
    """The sign-up code email as (subject, plain text, HTML)."""
    subject = f"AdBanao sign-up code: {code}"
    text = (
        f"{BRAND}\n\n"
        f"Your sign-up code is {code}\n\n"
        f"Type it on the AdBanao sign-up page to create your account. It works for {minutes} minutes.\n\n"
        "If you did not try to sign up, you can ignore this email. No account is made without this code."
    )
    rows = f"""<tr><td style="padding:8px 28px 0;font:16px/1.5 Arial,Helvetica,sans-serif;color:#25322b">Your sign-up code is</td></tr>
<tr><td style="padding:8px 28px 0"><div style="display:inline-block;padding:16px 28px;background:#e3f0e6;border:2px solid #b9d8c2;border-radius:12px;font:700 44px/1.1 'Courier New',monospace;letter-spacing:10px;color:{GREEN}">{escape(code)}</div></td></tr>
<tr><td style="padding:16px 28px 0;font:15px/1.5 Arial,Helvetica,sans-serif;color:#25322b">Type it on the {BRAND} sign-up page to create your account. It works for {minutes} minutes.</td></tr>
<tr><td style="padding:16px 28px 24px;font:13px/1.5 Arial,Helvetica,sans-serif;color:#6b766f">If you did not try to sign up, you can ignore this email. No account is made without this code.</td></tr>"""
    return subject, text, _wrap(subject, f"Your sign-up code is {code}. It works for {minutes} minutes.", rows)


def password_reset_email(link: str, minutes: int) -> tuple[str, str, str]:
    """The password reset email as (subject, plain text, HTML): a button, the same link as text, and what to do if unasked."""
    subject = "Set a new AdBanao password"
    text = (
        f"{BRAND}\n\n"
        "Someone asked to set a new password for your AdBanao account. If that was you, open this link:\n"
        f"{link}\n\n"
        f"It works once, for {minutes} minutes. After you save the new password, every device is signed out.\n\n"
        "If you did not ask for this, ignore this email; your password stays the same."
    )
    href = escape(link, quote=True)
    rows = f"""<tr><td style="padding:12px 28px 0;font:700 24px/1.25 Georgia,'Times New Roman',serif;color:{GREEN}">Set a new password</td></tr>
<tr><td style="padding:10px 28px 0;font:15px/1.55 Arial,Helvetica,sans-serif;color:#25322b">Someone asked to set a new password for your {BRAND} account. If that was you, press the button below.</td></tr>
<tr><td style="padding:20px 28px 0"><table role="presentation" cellpadding="0" cellspacing="0"><tr><td align="center" bgcolor="{GREEN}" style="background:{GREEN};border-radius:999px"><a href="{href}" style="display:inline-block;padding:14px 30px;font:700 16px/1 Arial,Helvetica,sans-serif;color:#ffffff;text-decoration:none;border-radius:999px">Set my new password</a></td></tr></table></td></tr>
<tr><td style="padding:14px 28px 0;font:13px/1.5 Arial,Helvetica,sans-serif;color:#6b766f">The link works once, for {minutes} minutes. After you save the new password, every device is signed out.</td></tr>
<tr><td style="padding:16px 28px 0;font:12px/1.5 Arial,Helvetica,sans-serif;color:#6b766f">Button not working? Copy this address into your browser:<br><span style="word-break:break-all;color:{GREEN}">{escape(link)}</span></td></tr>
<tr><td style="padding:16px 28px 24px;font:13px/1.5 Arial,Helvetica,sans-serif;color:#6b766f">If you did not ask for this, ignore this email; your password stays the same.</td></tr>"""
    return subject, text, _wrap(subject, f"Set a new {BRAND} password. The link works for {minutes} minutes.", rows)
