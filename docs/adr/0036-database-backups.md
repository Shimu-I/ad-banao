# ADR 0036: A nightly dump of the database goes to a private bucket, with a list of what it must contain

Status: proposed (2026-12-26, agent, task P7-04). Becomes accepted when the owner merges the pull request.

## Context
Supabase's free plan has no backups to download. P3-11 deletes columns, and P8-18 the photo bytes, for good, so a backup must exist that was
really restored. The repository and the logs of its workflows are public. A free Supabase project takes files up to 50 MB and 1 GB in all.

## Decision
- `scripts/backup_db.py` runs `pg_dump -Fc` for the schema `public` and the extension `citext`; Supabase's own schemas cannot be restored elsewhere.
- Rows are counted in the snapshot that `pg_dump` reads. The counts and the SHA-256 are stored beside the dump, written last. A restore checks both.
- A restore fills only an empty database, in one transaction. Its address has a setting of its own (`RESTORE_DATABASE_URL`).
- Kept: the newest backup of 7 days, then of 4 weeks before those. Only days and weeks that have a backup count.
- Backups have a bucket and keys of their own (`BACKUP_S3_*`), or a folder (`BACKUP_DIR`). They are never workflow artifacts, and the output names no address.
- The workflow `backup.yml` does nothing until the repository variable `BACKUP_ENABLED` is `true` (P8-11).

## Alternatives
- `supabase db dump`: needs Docker and one more tool, and gives SQL text without a check of what is in it.
- Restoring over a database with `--clean`: one wrong address would erase the live data.

## Consequences
- As long as the photos are in the database, a dump can be larger than 50 MB. The backups of P8-05 and P8-06 go to a folder; the nightly ones
  start after the photos are in the bucket (`copy-files`) and P8-18 has removed them from the database.
- Pictures in the bucket are not in the backup. A second copy of them is open (LEFTOVERS, P7-04).
- A backup in the project it protects is lost together with that project; the bucket should belong to another free project (P8-04).
- A dump holds personal data and password hashes. Whoever has the backup keys has all of it.
