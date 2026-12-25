# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P3 (started 2026-12-25 at the user's request, before PR #203 is merged; P2 exit gate passes except the deploy branch check; P1 people items still open: P1-25, P1-29, P1-31; P0-07 user-owned)
active: none; P2-01..15, P3-01..04 done on agent/work (draft PR #203)
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges
last_green: 2026-12-25 full gate PASS (PostgreSQL 18; backend tests on SQLite too), verify-e2e PASS on local APIs, verify-security PASS; Trivy and ZAP only in CI (no Docker here)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: P3-05 (files catalogue); after the user merges: check the deploy branch is green; P1 exit gate (verify-security, evidence site) still owed

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore),
  recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-25 P3-04 done: revisions 0034-0037 (details of brands and products in tables, currencies, compare_at_price, archived_at, CHECKs, unique active names), REG-006 fixed, a change locks its row, equal original price is 422, restored backups number names in use, ADR 0027 proposed; ADR 0026 roles confirmed by the user.
- 2026-12-25 P3-03 done: revisions 0030-0033 (workspaces, members, workspace_id with composite keys, one workspace per account), WorkspaceContext from X-Workspace, repositories take workspace_id, viewers read only, tests/integration/test_tenancy.py over the route table, ADR 0026 proposed.
- 2026-12-25 P3-02 done: revisions 0024-0029 (citext email, user_credentials, admin_factors, platform_role, status, canonical_email, session details, typed codes in one_time_codes), 7 idle days end a session, one account per Gmail mailbox, SQLite enforces foreign keys (REG-035), ADR 0025 proposed.
- 2026-12-25 P3-01 done: revisions 0016-0023 (constraint names, bigint ids, JSONB, public ids on users/brands/products/ads, timestamp defaults, updated_at trigger), app/db/conventions.py, domain/ids.py, ADR 0024 proposed; a database built by the old code and a new one end with the same schema.
- 2026-12-25 P2-15 done: AccountDataService, ReportService, NotificationService; the sign-in check ends its transaction; route length, no SQL in routers and no outside call in a transaction are held by tests; REG-032..034; two Ruff exceptions removed, three kept by user decision; UT-EMAIL-011 limit p > 0.0001 (user decision).
