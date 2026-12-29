# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P5 (the user starts each task). P0-P4 have no open row; what they still need is in P8-14 (deploy branch), P8-15 (people) and P8-16 (the baseline)
active: none; P2-01..15, P3-01..14, P3-18, P4-01, P4-02, P4-03, P4-04, P4-05, P4-06, P4-07, P4-08, P4-09, P4-10, P4-11, P4-12, P4-13, P4-14, P5-01, P5-02, P7-01, P7-04 done on agent/work (draft PR #203)
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges
last_green: 2026-12-28 backend suites (PostgreSQL 18 and SQLite), full gate, verify-e2e on local APIs and verify-security PASS; Trivy and ZAP only in CI (no Docker here)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: P5-03, then the P5 rows of TASKS.md from top to bottom (order and reasons: P5.md). Do not merge PR #203 before P8-05 is rehearsed: a merge deploys and runs 0014+ on production; after the user merges, check the deploy branch (P8-14)

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore),
  recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-29 P5-02 done: AI text and ad words may repeat a phone number, link or email address from the facts, in any spelling; any other is refused; RULESET_VERSION 2. `Facts.contacts` waits for P5-06.
- 2026-12-29 the user answered P8-15 (what is open: P8.md): 119 approved cases are in the catalogue with tagged tests, the baseline went from 90 to 11 files; new tasks P5-17 (hidden text), P5-18 (small photos) and P5-19 (no inline styles); the nine cases for notifications and reports followed (P4-13, P4-14 done).
- 2026-12-28 P5-01 done: the start logs whether the AI models are still offered (REG-001), API-AUTH-009 checks the other sessions, a test holds RENDERER_VERSION and RULESET_VERSION, every proposed case has a free ID and is in one list.
- 2026-12-28 plan revised at the user's request: audit of P0-P4, tasks moved so that no phase waits for a later one (P5-02, P5-08 and half of P6-10 are in P5), people's items in P8-15; a test keeps the ledger so.
- 2026-12-28 P4-12 done: the app is served at / and /next/ leads there; web/src has only app, features and shared; profile, create, Terms and Privacy use the common design; no Google Fonts, also not in the CSP; the old browser scripts are gone.
