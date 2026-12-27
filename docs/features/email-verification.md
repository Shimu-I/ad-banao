# Email verification at sign-up

When email is set up on the server, **Create account** does not create an account. It emails a 6-digit code, and the
sign-up screen asks for it. The account is created, already confirmed and signed in, only when the right code is
typed. Without email set up (local development, most tests) sign-up still creates the account at once, unconfirmed.

Added in #166 (code before sign-up, free Gmail sending), #168 (code-step buttons, HTML email) and #172 (drawn logo).
Task P4-12.

## Stack and services

| Part | What is used | Where |
| --- | --- | --- |
| API | FastAPI routes `POST /auth/signup`, `POST /auth/signup/verify`, `POST /auth/signup/resend` | `backend/app/api/v1/auth.py` |
| Request checks | Pydantic models (`SignupRequest`, `SignupCode` with `^\d{6}$`, `SignupToken`, `PendingSignupRead`) | `backend/app/schemas/auth.py` |
| Code rules | Pure Python: `secrets` for the code and token, SHA-256 (`hashlib`), constant-time compare (`hmac.compare_digest`) | `backend/app/domain/one_time_codes.py` |
| Pending sign-ups | SQLAlchemy service: start, find, resend, check, finish, forget old | `backend/app/services/pending_signups.py` |
| Database | PostgreSQL table `pending_signups`, Alembic migration `0010` (adds a table only; `users` is untouched) | `backend/alembic/versions/0010_pending_signups.py`, `backend/app/db/models.py` |
| Passwords | Salted scrypt (`hashlib.scrypt`), hashed before the row is stored; the 10,000 most common passwords are refused | `backend/app/domain/security.py` |
| Address checks | `email-validator` syntax, disposable-domain lists (refreshed weekly by `blocklist.yml`), DNS MX/A lookup, typo hint ("did you mean gmail.com?") | `backend/app/domain/email_policy.py`, `backend/app/services/email_policy.py` |
| Email text | One template: subject, plain text and HTML | `backend/app/domain/mail_templates.py` |
| Sending | `httpx` over HTTPS to a **Google Apps Script web app** on the owner's Gmail (`MailApp.sendEmail`); fallbacks: SMTP (`smtplib`), Mailjet API, Brevo API | `backend/app/providers/mail.py` |
| Settings | `GMAIL_SCRIPT_URL`, `GMAIL_SCRIPT_SECRET`, `MAIL_FROM_NAME`, optional `SMTP_*`, `MAILJET_*`, `BREVO_API_KEY`, `MAIL_FROM_EMAIL`, test-only `MAIL_SINK`, `MAIL_SINK_DIR` | `backend/app/core/config.py` |
| Web page | React + TypeScript: the sign-up page (`/next/signup`) with its code step, and `/next/verify-email`; English and Bangla text | `web/src/features/auth/`, `web/src/shared/i18n/locales/` |
| Hosting | Render free web service (blocks outgoing SMTP, allows HTTPS) | see [../07-operations.md](../07-operations.md) |
| Tests | pytest API and unit tests with the file mail sink; Selenium and Newman read the code through `GET /test/mail/latest` (only with `APP_ENV=test`) | `backend/tests/api/test_api_signup_code.py`, `backend/tests/unit/test_mail.py` |

The Apps Script itself, its one-time setup and the settings to copy are in
[../mail/gmail-apps-script.md](../mail/gmail-apps-script.md). The script's web-app URL and secret are private host
settings and are never committed.

## How it works

```mermaid
sequenceDiagram
    participant P as Sign-up page (React)
    participant A as API (FastAPI)
    participant D as Postgres (pending_signups)
    participant G as Apps Script on Gmail
    P->>A: POST /auth/signup (email, password, name, business)
    A->>A: check address, refuse if an account exists, hash password
    A->>D: insert row (token hash, code hash, expiry, sends = 1)
    A->>G: HTTPS POST {secret, to, subject, text, html}
    G-->>A: {"ok": true}
    A-->>P: 202 {signup_token, code_minutes: 10, resend_after: 60}
    P->>A: POST /auth/signup/verify (signup_token, code)
    A->>D: find row by token hash, check code
    A->>D: delete every pending row for this email
    A-->>P: 201 user + session cookie (email already confirmed)
```

### 1. Ask for a code: `POST /auth/signup`

1. The address is checked: valid syntax, not a disposable inbox, a domain that has a mail server, and a typo hint the
   person can confirm. A refused address answers 422 with a stable `code` (`disposable_email`, `undeliverable_domain`,
   `special_use_domain`, `email_typo`, `invalid_email`).
2. If an account with that email already exists, the answer is 409 **before** any email is sent.
3. The password is checked by the same password rules as everywhere and hashed with scrypt.
4. If no way to send email is set up, the account is created and signed in at once (201). Otherwise:
5. Pending sign-ups older than a day are deleted.
6. The send limit is checked for the address: one code a minute and five a day, counted over every pending attempt
   for that address. Too soon answers 429 with `Retry-After` and "Please wait N seconds..." or "You asked for five
   codes today...".
7. A row is added to `pending_signups` with a fresh random token (256 bits) and a fresh 6-digit code. Only SHA-256
   digests are stored: `token_hash` of the token, and `code_hash` of `token_hash:code`, so the code only matches inside
   the attempt it was sent for.
8. The email is sent. If sending fails, the row is deleted again and the answer is 502 "We could not send the
   email...", so a failed send leaves nothing behind.
9. The answer is 202 with `signup_token`, `code_minutes` (10) and `resend_after` (60). The page keeps the token in
   memory only (not in storage or a cookie).

### 2. Type the code: `POST /auth/signup/verify`

1. The row is found by the token's digest. No row, or a row older than a day, answers 404 "This sign-up has expired.
   Fill in the form again." and the page goes back to the form.
2. The code is checked with the same rules as every emailed code in the app:
   - older than 10 minutes: 400 "This code has expired. Ask for a new one."
   - wrong: 400 "That code is not right." and the try is counted;
   - after 5 wrong tries the attempt is locked: even the right code then gets 429 "Too many wrong tries. Ask for a new
     code."
3. The right code deletes **every** pending row for that email, then creates the user with `email_verified_at` set,
   records the `signup` and `email_verified` events, and starts a session (HttpOnly, SameSite=Lax cookie, `Secure` in
   production). If the email was taken in the meantime (two sign-ups at once), the answer is 409.

### 3. Send again: `POST /auth/signup/resend`

Same token, same limits (one a minute, five a day per address). A new code replaces the old one, which stops working;
the expiry restarts at 10 minutes and the wrong-try count goes back to 0. The page's **Send again** button counts down
the wait it was given, and reads the seconds from a 429 message.

### 4. Use a different email

The **Use a different email** button only goes back to the form on the page; nothing is sent to the server. The old
attempt stays in the table, unused, until an account is made for that address or the row is a day old.

### 5. The email

- Subject `AdBanao sign-up code: 123456`, so the code is visible in the notification and the inbox list.
- A plain-text part and an HTML part (table layout and inline styles, which mail apps support best), a hidden preview
  line, the code in large monospace, how long it works, and "If you did not try to sign up, you can ignore this
  email. No account is made without this code."
- No links at all.
- The logo (green rounded square with a white "a.") is drawn with a coloured table cell and text, not loaded as a
  picture, so there is nothing to fetch. "AdBanao" is written next to it.

### Accounts made before this

Accounts created before migration `0010` that never confirmed their address are sent to the "Confirm your email" page (`/next/verify-email`)
after signing in and confirm with `POST /auth/email/send` and `POST /auth/email/verify` (the code columns on `users`).
Until then the API answers 403 to creating brands, products and ads, approving, importing a backup, uploading product photos and logos, and
everything that asks an AI. The links in these emails and in reset emails begin with `FRONTEND_ORIGIN` online, never with the host a request names.

## Design decisions

| Decision | Why | Trade-off |
| --- | --- | --- |
| **No account until the code is right** (a separate `pending_signups` table instead of an unconfirmed user row) | Nobody can hold an address they do not own, typos do not leave dead accounts, and `users` only ever holds real people | One more table and three routes; an unfinished sign-up has to fill the form in again after a day |
| **One row per attempt, found by a random token** (several rows may share an email) | A stranger who starts a sign-up with someone else's address cannot change that person's attempt or use the code sent for it; the code is bound to the token | Old rows pile up until the daily clean-up on the next sign-up |
| **Only digests stored**: SHA-256 of token and of `token_hash:code`, scrypt for the password | A database leak gives no usable token, and the password is never stored in clear even before the account exists | A 6-digit code is easy to guess from its digest offline, but it is useless without the raw token, which only the browser holds |
| **10 minutes, 5 tries, 1 resend a minute, 5 a day** (shared constants with the other emailed codes) | 5 tries out of a million codes makes guessing hopeless; the send limits protect the Gmail quota and stop the form being used to flood someone's inbox | Someone who loses five emails waits until tomorrow. The routes are also limited per network address ([ADR 0020](../adr/0020-rate-limits-in-postgres.md)) |
| **Address checks before any email** (409 for an existing account, disposable and dead domains refused) | No email is wasted on addresses that cannot finish, and the quota is kept for real people | Saying "an account exists" lets someone test whether an address is registered (sign-in does not reveal this) |
| **Failed send deletes the row** | No half-made attempt that counts against the limits | The person retries the whole form |
| **Free resources only** | Student project with no budget | Free quotas and no own domain shape the rest of this table |
| **Gmail through a Google Apps Script web app** | Free; sends from a real Gmail inbox; called over HTTPS, which Render's free plan allows | About 100 emails a day on a free Gmail account ([Google's quotas](https://developers.google.com/apps-script/guides/services/quotas)); depends on one person's Google account |
| **Not SMTP on Render** | Render's free web services block outgoing ports 25, 465 and 587, so `smtplib` cannot connect | SMTP stays as a fallback for a laptop or a host that allows it |
| **Not Mailjet or Brevo** | Both want a sender domain we own; they did not accept the shared `onrender.com` address | Kept in code as optional fallbacks for a future own domain |
| **Several senders tried in order** (Apps Script, SMTP, Mailjet, Brevo) | A used-up daily allowance or an outage on one falls through to the next | The error lists every way that failed |
| **The script is locked by a shared secret and Google's own URL** | The web app must be reachable by "Anyone", so a secret in the body is the gate; the app rebuilds the URL from the deployment id so it only ever posts to `script.google.com` | Changing the secret means updating the script property and the host setting together |
| **Plain text + HTML, clear subject, no links** | That is what helps deliverability for free and keeps the code readable in every mail app | A brand-new Gmail sender has no reputation, so the first emails can still land in Spam; "Report not spam" fixes it over time |
| **Logo drawn from a table cell, not a picture** (#172) | Gmail and most mail apps hide remote pictures until the reader allows them, and Gmail never offers to load them for mail in Spam, which left an empty box; a drawn mark shows everywhere | Only a simple mark can be drawn this way, not detailed artwork |
| **Token in page memory only** | Nothing to steal from storage; refreshing the page simply starts over | A reload during the code step means filling the form in again |
| **Email off means instant accounts** | Local development and most tests need no mail setup | Online settings must have a sender set, or sign-up skips the code |

## Where to look when it breaks

- Server log line "Could not send the sign-up code: ..." gives each sender's reason (for example "the Gmail script
  refused the message (wrong secret)").
- 502 on sign-up: check `GMAIL_SCRIPT_URL` and `GMAIL_SCRIPT_SECRET` on the host and that the script was redeployed as
  a **new version** after edits ([setup](../mail/gmail-apps-script.md)).
- Codes arrive in Spam: expected for a new sender; mark one "Not spam".
- Locally, set `MAIL_SINK=file` to keep emails as JSON files instead of sending them.
