# ADR 0029: A daily clean-up that only reports until it is switched on

Status: proposed (2026-12-25, agent, task P3-06). Becomes accepted when the owner merges the pull request.

## Context
Pictures are stored before their row is saved (ADR 0028), and a failed change leaves bytes that nothing uses. P3-06 asks for a daily job
`files.gc` that deletes them, and files marked as deleted a week ago. Deleting a picture cannot be undone. The queue (ADR 0012) knows only jobs that
a person asked for, the free server sleeps, and two servers run side by side during a deploy.

## Decision
- **Report first.** The job always runs and logs its numbers. It deletes only with `STORAGE_GC_DELETE=true`; the default is a dry run.
  `python -m app.cli clean-files [--delete]` does the same by hand.
- **Rows, then objects.** Rows marked as deleted for 7 days go, unless something links to them. Then every object older than a day goes that no row
  of any workspace names. So shared bytes go with their last row, and one rule decides about bytes.
- **Names outside `files` count too:** ads name pictures by key until P3-07, and the old server writes the old columns until P3-11.
- **An upload wins.** An upload that finds bytes older than 12 hours writes them again, and the clean-up deletes an object only if it is still older than
  a day at that moment. Saving a row that was marked as deleted locks and unmarks it.
- **Only the app's own folders** are listed, so other things in a bucket are safe.
- **A job without a person:** `jobs.user_id` may be empty (`0041`). The worker asks at its start and every hour whether a daily job is due; a
  unique index allows one unfinished job of each such kind. These kinds are not part of the API.

## Alternatives
- Deleting from the first run: a mistake, or two databases that share one folder, would cost pictures for good.
- A scheduled GitHub workflow or cron service: needs an admin endpoint or database access from outside, and one more secret.
- Marking an object and deleting it a day later: safer still, but needs a table of objects; their age says nearly the same.
- A lock around each upload: it would hold a transaction open during a storage call (ADR 0018).

## Consequences
- Someone has to read the numbers and switch deleting on (go-live, P8). Until then unused pictures stay.
- With S3 the age is asked right before the delete, because S3 has no "delete if older". An upload within those few milliseconds could lose
  its bytes. The database storage decides in one statement.
- On SQLite there is no worker, so only the command cleans up.
- Nothing marks files as deleted yet; P3-07 can, once ads link to their files.
- The clean-up runs in the only worker thread, so ad jobs wait while it runs.
