# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P3 (started 2026-12-25 at the user's request, before PR #203 is merged; P2 exit gate passes except the deploy branch check; P1 people items still open: P1-25, P1-29, P1-31; P0-07 user-owned)
active: none; P2-01..15 and P3-01 done on agent/work (draft PR #203)
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges
last_green: 2026-12-25 full gate PASS (PostgreSQL 18 and SQLite), verify-e2e PASS on local APIs; Trivy and ZAP only in CI (no Docker here)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: P3-02 (identity split); after the user merges: check the deploy branch is green; P1 exit gate (verify-security, evidence site) still owed

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore),
  recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-25 P3-01 done: revisions 0016-0023 (constraint names, bigint ids, JSONB, public ids on users/brands/products/ads, timestamp defaults, updated_at trigger), app/db/conventions.py, domain/ids.py, ADR 0024 proposed; a database built by the old code and a new one end with the same schema.
- 2026-12-25 P2-15 done: AccountDataService, ReportService, NotificationService; the sign-in check ends its transaction; route length, no SQL in routers and no outside call in a transaction are held by tests; REG-032..034; two Ruff exceptions removed, three kept by user decision; UT-EMAIL-011 limit p > 0.0001 (user decision).
- 2026-12-25 P2 exit gate review: fails on 3 routes over 15 lines and 4 routes that call storage inside an open transaction; import-linter, Postgres tests and OpenAPI file pass; deploy branch check waits for the merge (LEFTOVERS, P2 exit gate review).
- 2026-12-25 P2-14 done: error envelope everywhere, cursor pages on six lists (admin Users and Activity keep numbered pages, user decision), operation ids, catalogue enums in schemas, tests/contract/openapi.json with `make openapi` (ADR 0023 proposed); the last due P2 cases (API-FUZZ-002, UT-GRD-010, PM-SEC-003/004); fixed REG-030 (fact numbers taken for a phone), REG-031 (NUL character gave 500).
- 2026-12-25 P2-13 done: /health/ready (database, storage, Raqm reported), access line with route, duration and user id, optional Sentry without values (ADR 0022 proposed), 10 s connect limit; fixed REG-027 (error line without request id), REG-028 (statement values in logs), REG-029 (query strings in the container log).
