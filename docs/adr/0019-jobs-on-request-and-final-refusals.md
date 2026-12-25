# ADR 0019: Clients ask for a job with `Prefer: respond-async`, and refusals are never retried

Status: proposed (2026-12-25, agent, task P2-08). Becomes accepted when the owner merges the pull request.

## Context
ADR 0012 decided on a `jobs` table and one worker thread, with 202 and a `job_id` for long work. The existing API tests, the
Postman collection and a browser test (E2E-AD-001) read the ad from the 201 answer of `POST /products/{id}/ads`, and P2
keeps the public API as it is. The catalogue allows either (PM-AD-001: "201 (or 202 + poll after P2-08)").

## Decision
- The client chooses. With `Prefer: respond-async` (RFC 7240) the four long ad routes answer 202 `{job_id, status}` and a
  `Location`; without it they answer with the ad, as before. The create page sends the header for rewrites and AI
  backgrounds. Its autosave (`PATCH`) uses no AI and stays inline. Creating an ad waits for a decision on E2E-AD-001, whose
  script reads the ad from that answer in the browser.
- Ownership is checked before queueing (404 at once). Everything else is checked when the job runs, and a refusal is kept on
  the job as `status`, `code` and `detail`, so the page shows the same message either way.
- An `AppError` (not ready, limit used, AI service down) ends the job: the person is told at once and can press again. Only
  a crash is retried: after 30 s, then 120 s, three attempts in all.
- Each claim has its own token. A worker that was silent for over 5 minutes loses the job and cannot overwrite the result
  of the one that took it over.
- With no worker (SQLite, or `APP_JOB_WORKER=false`) the job runs before the 202 is sent, with one attempt.

## Alternatives
- Always 202: breaks every client and the existing tests.
- A second set of routes for generation: two paths to keep in step for the same use case.
- Retrying AI service failures too: the person would watch a spinner for minutes when an answer is available at once.

## Consequences
- A client that does not send the header still waits for the AI inside its request.
- A job can run twice when its worker dies after saving and before saying so. A repeated edit changes nothing new; a
  repeated creation leaves a second draft. P3-07 (ad versions) can close this.
- Finished jobs are deleted after 7 days, when the same person queues another one.
- The idle worker looks at the table every 15 seconds; new jobs wake it at once.
