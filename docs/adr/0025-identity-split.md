# ADR 0025: Passwords, admin factors and codes leave the users table

Status: proposed (2026-12-25, agent, task P3-02). Becomes accepted when the owner merges the pull request.

## Context
`users` held the profile, the password, the admin's secret word and the typed email code. Every query that needed a name also read
the secrets, and an account could not exist without a password.

## Decision
- `user_credentials` holds the password and `admin_factors` the secret word. The model keeps `password_hash` and
  `admin_secret_hash` as properties, so there is one way to change them.
- `platform_role` and `status` replace `role` and `is_active`, with values the database checks. `role` and `is_active` stay as names
  in Python and in the API.
- One row of `one_time_codes` is one email: it can carry a link and a typed code, and using either one uses up the row.
- Emails are `citext` (`NOCASE` on SQLite).
- **One account per mailbox:** sign-up refuses another spelling of a Gmail address that has an account (dots, `+tag`,
  googlemail.com). Accounts that already shared a mailbox stay; the oldest holds the `canonical_email`.
- **Sessions** end after 14 days or 7 days without a request. `last_seen_at` is written at most once an hour.
- **`ip_hash`** is a digest of the session token and the network address. The token is not stored, so the address cannot be
  recovered by trying all of them. It can only tell whether a live session still comes from the same network.
- The old columns stay until P3-11. The app no longer reads or writes them; the downgrade of 0029 copies the current values back.

## Alternatives
- A plain digest of the address: all IPv4 addresses can be tried in minutes.
- Writing old and new columns side by side: two places for one password, for a deploy window of about a minute.
- Separate rows for link and code: the limit of five emails a day would count each email twice.

## Consequences
- A password, role or suspension changed by the old server while the new one starts is lost.
- Until P3-11 an old password hash stays in `users.password_hash` after the password is changed. Nothing accepts it.
- PostgreSQL needs the `citext` extension; the owner of the database can install it (0024 does).
- SQLite now enforces foreign keys, as PostgreSQL does (REG-035).
