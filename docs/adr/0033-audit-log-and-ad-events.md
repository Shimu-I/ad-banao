# ADR 0033: The audit log says who did what to which thing, and ads have events of their own

Status: proposed (2026-12-26, agent, task P3-10). Becomes accepted when the owner merges the pull request.

## Context
A line of `activity_events` named the account it concerned and sometimes an admin. It did not say which brand, product or ad it was
about, in which workspace, or which request caused it. How ads are made could be counted only from the text of these lines.

## Decision
- `audit_events` holds the actor, the workspace, the subject (kind and public id), the action, `metadata` and the request id. The
  subject is no foreign key: a line outlives what it is about.
- `actor_user_id` is who acted. For what an admin does to an account (`BY_ADMIN` in `app/domain/events.py`) that is the admin, and
  it is empty when the change came from the server settings or the command line. A failed sign-in names the account that was tried,
  which need not be the person who tried.
- `ad_events` has one row for each step of an ad (created, edited, rewritten, background painted, reverted, checked, approved,
  downloaded) with the version it happened to. It is written together with the audit line and goes with the ad.
- Both are still written after the change is committed (ADR 0018). The admin API and pages answer the same as before.
- Deleting an account empties the actor, the subject and the workspace of its lines.
- The table is copied, not renamed (decided by the user, 2026-12-26): the old server can go on during a deploy. `activity_events` stays,
  unused, until P3-11.

## Alternatives
- Rename in place, as the task said: for about a minute of each deploy the old server could write no lines and its admin pages failed.
- Guessing the brand, product or ad of old lines from their text: names change and repeat, so some links would be wrong.

## Consequences
- Old lines have no request and no brand, product or ad. They have a workspace only when the person belongs to exactly one.
- `ad_events` starts empty: numbers about ads from before this revision come from the audit log.
- What the old server writes during the deploy stays in the old table only.
- Work done by the job worker has `job-worker` as its request id.
- The two indexes with a time are not descending: PostgreSQL reads them backwards just as fast.
