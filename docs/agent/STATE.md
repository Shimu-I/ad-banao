# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P3 (started 2026-12-25 at the user's request, before PR #203 is merged; P2 exit gate passes except the deploy branch check; P1 people items still open: P1-25, P1-29, P1-31; P0-07 user-owned)
active: P3-18, built; waits for the user's decision about the OAuth cases; P2-01..15, P3-01..14, P7-01, P7-04 done on agent/work (draft PR #203)
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges
last_green: 2026-12-27 backend suites (PostgreSQL 18 and SQLite), full gate, verify-e2e on local APIs and verify-security PASS; Trivy and ZAP only in CI (no Docker here)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: the user decides whether the catalogue cases of the cut OAuth tasks (P3-15..17) leave the catalogue or move to a later phase; then P3-18 and P3 close. Do not merge PR #203 before P8-05 is rehearsed: a merge deploys and runs 0014+ on production; after the user merges: check the deploy branch is green; P1 exit gate (verify-security, evidence site) still owed

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore),
  recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-27 P3-18 built: the 10,000 most common passwords (SecLists, MIT, shipped in app/data) are refused at sign-up, change and reset; PM-AUTH-004 runs in Newman at the mail-sink stack (mail_url).
- 2026-12-27 P3-11 done: revisions 0051-0053 drop the old columns and tables, run on local databases only; they refuse when a password, version or words would be lost; ads always have a version; photo bytes split off to P8-15 by the user; ADR 0037 proposed.
- 2026-12-26 P7-04 done: scripts/backup_db.py (`make backup`, `make restore`; 7 daily, 4 weekly, rows compared), timed local drill in 07-operations, backup.yml off until BACKUP_ENABLED (P8-11), ADR 0036 proposed.
- 2026-12-26 P7-01 done: signed picture links (5 min), S3_PATH_STYLE, `python -m app.cli copy-files` (verified by SHA-256, tried on test data only), database storage refused online once a bucket is set, moto instead of the archived MinIO, ADR 0035 proposed.
- 2026-12-26 P3-14 done: emailed links begin with FRONTEND_ORIGIN online (REG-038), unconfirmed accounts cannot import or use the AI (REG-039), sender setup and SPF/DMARC caveat in 07-operations, ADR 0034 proposed.
