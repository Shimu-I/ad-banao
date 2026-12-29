# ADR 0022: What readiness checks, and what an error report may contain

Status: proposed (2026-12-25, agent, task P2-13). Becomes accepted when the owner merges the pull request.

## Context
A monitor could see that the process runs, but not whether it can work. Errors were visible only to someone reading the log.
Error trackers collect a lot by default (requests, variables, statements), and our errors can quote emails.

## Decision
- `/health` asks nothing. `/health/ready` checks the database (`SELECT 1`), the file storage and Raqm, and answers 503 when
  the database or the storage is down. Missing Raqm is reported; in production it counts as down since Bangla ads are drawn (P5-03, ADR 0043).
- Sentry starts only when `SENTRY_DSN` is set. It gets the app's own ERROR lines and nothing else: no other integrations,
  tracing, breadcrumbs or log shipping.
- Values are dropped, not searched for secrets: exception messages, log arguments, variables and extra fields never leave the
  server. The request id in the report finds the full line in our log.
- Database engines hide statement values in their errors, and the container runs uvicorn without its own access log.

## Alternatives
- Counting missing Raqm as not ready now: the current image has no package for it, so the site would report itself down.
- Sentry's own scrubbing: a list of key names, which does not see an email inside a message.

## Consequences
- A Sentry report alone may not explain an error; the log is needed, and Render keeps it only for a limited time.
- Messages of libraries (uvicorn, SQLAlchemy) are not reported, so a failed start shows up in the deploy, not in Sentry.
