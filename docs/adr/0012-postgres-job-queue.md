# ADR 0012: A PostgreSQL job queue instead of a message broker

Status: accepted (2026-12-16). Recorded from the agreed plan (task P2-08).

## Context
Writing ad words, painting an AI background and rendering can take from seconds to a minute (free AI services are slow
and rate limited). Today they run inside the HTTP request, which ties up the single worker, risks the host's request
timeout, and tempts code to call the network while a database transaction is open. The app runs as one Docker service on
Render's free plan (512 MB, sleeps when idle) with PostgreSQL on Neon's free plan, and everything must stay free with no
card (invariant 7). There is no separate free background-worker service in this setup.

## Decision
- Long work becomes a **job** stored in a `jobs` table in the existing PostgreSQL database.
- `app/jobs/queue.py`: enqueue; claim with `SELECT ... FOR UPDATE SKIP LOCKED`, so two workers never take the same job;
  heartbeat while running; retry with backoff up to `max_attempts`; a job whose heartbeat is older than 5 minutes is
  reclaimed (it was running when the service stopped or slept).
- `app/jobs/worker.py`: one daemon thread started in the app's lifespan, concurrency 1 (memory limit), stopped
  gracefully on shutdown.
- First kinds: `ad.generate_copy`, `ad.ai_background`, `ad.render`.
- API: starting long work returns 202 with a `job_id`; `GET /jobs/{id}` reports its state; the create page polls. Fast
  paths with no AI may still run inline. A request returns in under 300 ms.
- On SQLite (fast tests) the worker is off and jobs run inline, so tests stay deterministic.

## Alternatives
- **Redis with RQ, Celery or Dramatiq.** The standard choice, but it adds a second service to host, secure and keep on a
  free tier, plus a second place where state lives. Not justified for a handful of job kinds and one worker.
- **FastAPI background tasks.** No extra pieces, but work is lost when the process restarts or the free service sleeps,
  there are no retries, and nothing reports progress to the page.
- **A hosted queue (cloud task or queue services).** Free tiers exist, but each brings another account, region and
  failure mode, and some need a card.

## Consequences
- No new service or account: the queue is transactional with the data it changes, and a job can be enqueued in the same
  transaction as the ad edit.
- Retries, progress and crash recovery come from the table (the catalogue has crash-recovery cases such as IT-JOB-002).
- Throughput is low (one job at a time) and the worker sleeps with the free service; acceptable for this load. When the
  service wakes, stale jobs are reclaimed.
- Polling adds requests from the page; a later change may use server-sent events.
- The database carries a little extra write load (heartbeats), and finished jobs pile up until a cleanup step is added
  (to be logged as a task when P2-08 lands).
