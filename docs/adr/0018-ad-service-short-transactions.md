# ADR 0018: AdService works on the request's session in short transactions; activity lines are written after commit

Status: proposed (2026-12-25, agent, task P2-05). Becomes accepted when the owner merges the P2-05 pull request.

## Context
The ads router held every ad use case. It read the ad, called the AI (seconds), drew the picture and wrote to storage
while the request's transaction was open, and copied the approval reset four times. The unit of work from ADR 0017 had no
user yet. Tests give each request a shared session that is rolled back after the test (`get_db` override), so a service
that opened its own sessions from the app's sessionmaker would escape that rollback.

## Decision
- `app/services/ads.py` `AdService` holds create_draft, edit, rewrite_field, set_ai_background, verify, approve,
  download and the reads. Routes call one method and map the result; each is under 15 lines.
- The service opens units of work on the request's session (`request_units(session, publish)`, with
  `UnitOfWork(owns_session=False)`): leaving a block rolls back what was not committed and leaves the session for
  `get_db` to close.
- A change runs in two short transactions: read what it needs (a `_Snapshot` of plain values), leave the block, call
  the AI, draw and store the PNG with no transaction open, then reopen, check the ad's content hash is still the one
  drawn from (else 409 "changed meanwhile") and save through `_record_edit`, the one place that takes back approval.
- Activity lines are `DomainEvent`s; `activity_log(session)` writes them after the commit in their own transaction.
  A failure to write them is logged, not returned as an error, because the change is already saved.
- Drawing a scene (`check_choices`, `render_scene`) moves from `app/domain/ads.py` to `app/rendering/drawing.py`, so
  the domain no longer imports the renderer and the P2-05 import-linter ignores are gone. Pure scene edits
  (`edited_scene`, `rewritten_scene`, `with_texts`) move from the router into the domain.
- `reject_bad_words` moves from `api/v1/common.py` to `app/services/text_checks.py` so services can call it.

## Alternatives
- Service sessions from the app's sessionmaker: escapes the test rollback and needs a second override; rejected.
- Activity line in the same transaction as the change (as before): atomic, but it is the event publishing ADR 0017
  chose and IT-UOW-002 specifies; a lost line costs less than a failed request after a saved change.
- One transaction with a row lock across the AI call: holds a connection for seconds on a free-tier pool.

## Consequences
- No AI or storage call runs inside a transaction the service opened. Long AI calls leave the request in P2-08 (jobs).
- Since P2-15 the sign-in check ends its own transaction too: `AuthService.current_session` returns the session and its
  account detached from the database session, so a route starts with no transaction open and reading `user.id` runs no query.
  To change the account, a service loads it again in its own unit of work.
- Two concurrent edits of one ad: the second gets 409 instead of silently overwriting the first.
- An activity line can be missing if its write fails after a commit; the failure is in the log.
- Tests that imported `render_scene`/`check_choices` from `app.domain.ads` import them from `app.rendering.drawing`.
- CatalogueService (P2-06) follows the same pattern for brands and products; its uploads screen and store the picture
  between two transactions, and an `IntegrityError` at commit becomes the name Conflict.
- AuthService, ProfileService and AdminService (P2-07), AccountDataService, NotificationService and ReportService (P2-15) follow the same
  pattern. Emails are sent between two transactions.
  Admin controls carry `DomainEvent.actor_id`, so their audit line too is written after the change is committed. Creating
  an account, telling the admins and opening its first session are now one transaction instead of three.
