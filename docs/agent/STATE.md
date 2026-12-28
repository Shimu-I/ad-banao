# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P4 (started 2026-12-27 at the user's request); P3 (started 2026-12-25 at the user's request, before PR #203 is merged; P2 exit gate passes except the deploy branch check; P1 people items still open: P1-25, P1-29, P1-31; P0-07 user-owned)
active: none; P2-01..15, P3-01..14, P3-18, P4-01, P4-02, P4-03, P4-04, P4-05, P4-06, P4-07, P4-08, P4-09, P4-10, P4-11, P4-12, P7-01, P7-04 done on agent/work (draft PR #203)
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges
last_green: 2026-12-28 backend suites (PostgreSQL 18 and SQLite), full gate, verify-e2e on local APIs and verify-security PASS; Trivy and ZAP only in CI (no Docker here)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: P5-01, or P4-13 (needs catalogue cases from the team) (every P3 task is done or skipped; the P3 exit gate still needs the deploy branch check). Do not merge PR #203 before P8-05 is rehearsed: a merge deploys and runs 0014+ on production; after the user merges: check the deploy branch is green; P1 exit gate (verify-security, evidence site) still owed

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore),
  recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-28 P4-12 done: the app is served at / and /next/ leads there; web/src has only app, features and shared; profile, create, Terms and Privacy use the common design; no Google Fonts, also not in the CSP; the old browser scripts are gone.
- 2026-12-28 P4-11 done: every word of the app is in the locales (a test reads the code for others), create and profile have the language switch, the axe gate is on for every page in both languages and themes, manifest and icons, reduced motion everywhere; REG-040.
- 2026-12-28 P4-10 done: the admin console is features/admin (7 addresses, filters in the address, charts with tables, en and bn); GET /admin/session guards it; the old Admin pages, adminCopy.ts and the untyped api() are gone.
- 2026-12-28 P4-09 done: the dashboard is a gallery (features/ads; status and product filters, cursor pages) and /ads/<id> has checks, Approve, Download, Share, post text and history with revert; GET /ads?status= and the picture of a version; the old Dashboard is gone; E2E-MOB-001 added.
- 2026-12-28 P4-08 done: /brands and /products (RHF + Zod, logo and photo, archive at once, restore) on a shared CollectionPage inside the new top bar (app/AppFrame); photoPrep is in shared/lib; E2E-CAT-001 on desktop and mobile.
