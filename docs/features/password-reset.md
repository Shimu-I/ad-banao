# Forgot and reset password

Redesigned pages and a styled email. Added in #184. Task P4-12.

## Flow

1. **Forgot password** (`/next/forgot`): the person enters their email. The answer is always the same ("Check your
   inbox"), whether or not an account exists, so the page cannot be used to find out who has an account.
2. If an account exists, an email with a button and the plain link is sent. The link is valid for **30 minutes** and works once.
3. **Reset** (`/next/reset?token=…`): a new password with show/hide, then "Password changed" and a sign-in button.
   Resetting ends the person's other sessions.

## Stack

| Part | What is used | Where |
| --- | --- | --- |
| Routes | `POST /auth/password/forgot` (202), `POST /auth/password/reset` (204) | `backend/app/api/v1/auth.py` |
| Token | Random token, only its SHA-256 stored, in `one_time_codes` with purpose `password_reset` | `backend/app/domain/one_time_codes.py` |
| Email | `password_reset_email` builds subject, plain text and HTML (button, link as text, expiry) from the same layout as the sign-up code email | `backend/app/domain/mail_templates.py` |
| Sending | Same mail provider as sign-up: Gmail through an Apps Script, SMTP and others as fallback | `backend/app/providers/mail.py` |
| Pages | `ForgotPassword.tsx`, `ResetPassword.tsx`, in the frame all sign-in pages share (`AuthLayout.tsx`, with the language and theme switches) | `web/src/features/auth/` |

## Decisions

- **One email layout for every message** (`_wrap`), so new emails look the same and are tested together.
- **HTML and plain text are both sent**, so the email is readable in clients that block HTML.
- **The same frame as the sign-in pages** keeps the language switch in one place.

## Tests

`backend/tests/unit/test_mail_templates.py` (both bodies, the link, the expiry), `passwordAndEmail.test.tsx` (steps, errors,
the `data-testid` hooks the browser tests use) and the end-to-end reset case.
