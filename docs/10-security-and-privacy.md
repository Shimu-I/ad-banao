# Security and privacy

The controls that protect accounts, data, uploads and secrets, what is promised about privacy and legal wording, and
what is still open. To report a vulnerability, see [SECURITY.md](../SECURITY.md).

## Controls in place

| Area | Control |
| --- | --- |
| Passwords | scrypt with a random salt per password (standard library); at least 8 characters, not all digits, at least 3 different characters, not one of the 10,000 most common ones (a list shipped with the app, no network) |
| Sessions | Random token in an httpOnly, `SameSite=Lax` cookie (`Secure` in production), 14 days, or 7 days without use; only its SHA-256 is stored; signing in issues a new token and ends the session the browser sent (no fixation); sign-out deletes the session |
| Security headers | Every response (P2-12): `Content-Security-Policy` (`default-src 'self'`, images `'self' data: blob:`, fonts and styles only from the app itself, `frame-ancestors 'none'`, no objects; scripts `'self'` plus the SHA-256 of the React page's one inline theme script, and `'wasm-unsafe-eval'` when the build contains WebAssembly for background removal, which allows WebAssembly but no JavaScript from text), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy` (camera, microphone, geolocation, payment, usb off), and `Strict-Transport-Security` (one year, production only). Styles are `'self'` plus the SHA-256 of the one `<style>` block of the React page (P5-19). Nothing gets `'unsafe-inline'`, for scripts or styles. A `style` prop in React still works, because React sets it from its script; a `style` attribute in HTML text or a `<style>` element added by a script is refused, and the browser tests fail when a page needs one |
| CSRF | Double-submit token (P2-12): the API sets a `csrf_token` cookie (readable by the page, `SameSite=Lax`, `Secure` in production); a POST, PATCH, PUT or DELETE under `/api/v1` that carries the sign-in cookie must send the same value in `X-CSRF-Token`, otherwise 403 `csrf_token`. A request whose `Origin` is another site is refused with 403 `csrf_origin`. The web app wraps `fetch` once (`web/src/shared/api/csrf.ts`); the Postman collection sends the header too |
| Email | Verification by a short code (stored as SHA-256, expires, limited tries); creating content and approving need a verified address |
| Authorisation | Every business query is filtered by the owner; another person's id answers 404. Tests prove one user cannot read another's brand, product or ad |
| Roles | Stored only in the database; sign-up, profile and every user-facing route ignore a `role` field (tested) |
| Uploads | Size limit (12 MB; any request body over 13 MB is refused with 413 before it is read in full), pixel limit (25 MP, checked from the header before decoding), type checked from the content, not the name; original bytes stored under their SHA-256; never executed or served from the app folder; every response carries `X-Content-Type-Options: nosniff` |
| Photo content | Vision check by Cloudflare or Gemini when a key is set (a shrunk copy is sent; the privacy page says so); the upload is marked "not checked" otherwise |
| Text | Rude-word filter on names, descriptions and ad text; user text is quoted as data in AI prompts and prompt-injection phrases are flagged |
| Injection | Parameterised queries only (SQLAlchemy) |
| CSV export | Spreadsheet formulas neutralised |
| Errors and logs | Generic message and a request id to the client; stack traces only in the log; no query strings, secrets or personal data in logs; database errors are logged without the values of the statement. PostgreSQL can still name the clashing value of a duplicate key in the log |
| Production start | The API refuses to start with unsafe settings (non-https origin, development database password, local storage, `ADMIN_EMAILS` set) |
| Container | Runs as a normal user, never root; hash-checked packages only |
| Secrets | Environment variables only; `.env` ignored by git; secret scanning on GitHub |
| Backups and imports | A backup ZIP uploaded by a person is treated as untrusted: size, entry-count and per-file limits, only named files read, pictures accepted only if their SHA-256 matches the name and they decode as the right image type |
| Dependencies | Pinned lock files with hashes; Renovate updates with security fixes at once ([09-contributing.md](09-contributing.md#dependencies)) |
| Emailed links | Random 256-bit tokens, stored only as SHA-256, single use, 30 minutes ([ADR 0034](adr/0034-emailed-links-are-stored-tokens.md)); online they begin with the site's own address, never with the request's Host header |
| Pictures in a bucket | The bucket is private. After the session and owner checks the browser gets an address signed for that one picture, valid for 5 minutes ([ADR 0035](adr/0035-signed-picture-links.md)) |
| Unconfirmed accounts | Cannot create or import content or use the AI (403) |

## Admin access

- Admins sign in on a separate page with email, password and a secret word (scrypt hash, case sensitive, 6 to 128
  characters, set on the server only). Only a session made there opens the admin area; an admin's normal sign-in does
  not. Every failure gives the same message, so emails cannot be probed. Failed admin sign-ins are logged.
- Admin routes answer 401 when signed out and 403 for everyone else (tested for every route).
- `ADMIN_EMAILS` works only in development and tests. In production the first admin is made on the command line by
  whoever runs the server (`make admin EMAIL=...`).
- Suspending ends the person's sessions at once. Nobody can suspend or demote themselves or the last active admin.
- Every admin action is written to the audit log with the admin's identity, the account it was done to and the request id ([ADR 0033](adr/0033-audit-log-and-ad-events.md)).

## Privacy

- People are told plainly that free AI providers may use what they submit; nothing confidential is promised on free
  tiers. Prompts to AI providers never contain secrets.
- Only what the service needs is stored: account details, the brand and product facts, uploaded images and the ads.
- A session remembers the browser's description (user agent) and a digest of its network address. The digest includes the
  session token, which is not stored, so an address cannot be found from it. Both go when the session ends.
- People can download a backup of their data and delete their account themselves (Profile). Deleting removes the account
  and everything made with it; the audit log keeps only that an account was deleted, with no name or address
  ([features/account-data.md](features/account-data.md)).
- Sign-in, sign-up, codes, password reset and AI routes are limited per network address and per account (429, [ADR 0020](adr/0020-rate-limits-in-postgres.md)).
- AI backgrounds also have a daily limit per person that a restart does not reset ([ADR 0032](adr/0032-daily-ai-allowance-in-the-database.md)).
  Addresses and emails are kept there only as digests, for about a day.

- Error reports to Sentry are off unless `SENTRY_DSN` is set. A report holds the error's type, the stack with our source
  lines, our own log text before its values are filled in, and the request id. Exception messages, variables, requests and
  user details are never sent ([ADR 0022](adr/0022-readiness-and-error-reports.md)).

## Legal wording

- The tool flags likely issues; it is not legal advice. Results say "no issues detected", never "guaranteed compliant".
- Planned, not built yet: people confirm that they own the photos and logos they upload, and restricted products
  (alcohol, tobacco, medicine) get a warning.
- Approvals and who made them are recorded.

## Open items

| Item | Task |
| --- | --- |
| Set `APP_CLIENT_IP_HEADER` at go-live, so the per-address rate limit cannot be avoided with a made-up header | P8 |
| Rate limit on the current password (change password, delete account; needs a signed-in session) | not planned yet |
| Security pipeline: Semgrep, pip-audit, osv-scanner, npm audit, gitleaks, Trivy, Hadolint, ZAP | P1-17 |
| `npm audit` reports high and critical findings in the Newman test tooling (dev only, not shipped) | P1-17 |
| Workspaces: tenant isolation by `workspace_id` | P3-03 |
| Revoke every key used during development and turn Renovate on | P8-03 |

The earlier table is in the archive: [11-security-and-legal.md](archive/11-security-and-legal.md).
