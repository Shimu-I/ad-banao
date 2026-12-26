# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P3 (started 2026-12-25 at the user's request, before PR #203 is merged; P2 exit gate passes except the deploy branch check; P1 people items still open: P1-25, P1-29, P1-31; P0-07 user-owned)
active: none; P2-01..15, P3-01..07 done on agent/work (draft PR #203)
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges
last_green: 2026-12-26 backend suites (PostgreSQL 18 and SQLite), full gate, verify-e2e on local APIs and verify-security PASS; Trivy and ZAP only in CI (no Docker here)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: P3-08 (verification runs, v_ad_state); after the user merges: check the deploy branch is green; P1 exit gate (verify-security, evidence site) still owed

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore),
  recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-26 P3-07 done: revisions 0042-0044 (ad_versions, renders, post texts, approvals, backfill as version 1), every edit adds a version under a row lock, checks and approvals name one version, history and revert endpoints, replaced pictures are marked as deleted, REG-037 (flaky factory), ADR 0030 proposed.
- 2026-12-25 P3-06 done: revision 0041 (jobs without a person), daily job files.gc and command clean-files, dry run unless STORAGE_GC_DELETE=true, uploads renew bytes older than 12 h, storages list objects with their age, ADR 0029 proposed.
- 2026-12-25 P3-05 done: revisions 0038-0040 (files, product_images, links from brands and users, backfill of every named picture), StorageService stores bytes before the row, account deletion removes old drawings too, ADR 0028 proposed.
- 2026-12-25 P3-04 done: revisions 0034-0037 (details of brands and products in tables, currencies, compare_at_price, archived_at, CHECKs, unique active names), REG-006 fixed, a change locks its row, equal original price is 422, restored backups number names in use, ADR 0027 proposed; ADR 0026 roles confirmed by the user.
- 2026-12-25 P3-03 done: revisions 0030-0033 (workspaces, members, workspace_id with composite keys, one workspace per account), WorkspaceContext from X-Workspace, repositories take workspace_id, viewers read only, tests/integration/test_tenancy.py over the route table, ADR 0026 proposed.
