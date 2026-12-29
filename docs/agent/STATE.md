# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P5 (the user starts each task). P0-P4 have no open row; what they still need is in P8-14 (deploy branch), P8-15 (people) and P8-16 (the baseline)
active: none; P2-01..15, P3-01..14, P3-18, P4-01, P4-02, P4-03, P4-04, P4-05, P4-06, P4-07, P4-08, P4-09, P4-10, P4-11, P4-12, P4-13, P4-14, P5-01, P5-02, P5-03, P5-04, P5-05, P7-01, P7-04 done on agent/work (draft PR #203)
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges
last_green: 2026-12-28 backend suites (PostgreSQL 18 and SQLite), full gate, verify-e2e on local APIs and verify-security PASS; Trivy and ZAP only in CI (no Docker here)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: P5-06, then the P5 rows of TASKS.md from top to bottom (order and reasons: P5.md). Do not merge PR #203 before P8-05 is rehearsed: a merge deploys and runs 0014+ on production; after the user merges, check the deploy branch (P8-14)

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore),
  recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-29 P5-05 done: palette engine (app/domain/palette.py, ADR 0045): five roles from 1-5 swatches, always readable (4.5 and 3.0), occasions blend with the brand accent. No ad uses it yet (P5-10, P5-11). Its CI run found REG-041 (the create page drew after it was left), fixed.
- 2026-12-29 P5-04 done: playbook v1 (app/ai/playbook, ADR 0044) from the team plan, checked at start-up and against schema.json in CI; a recorded version never changes. No ad uses it yet (P5-05, P5-10, P5-11).
- 2026-12-29 P5-03 done: ads draw Bangla and the taka sign (Noto Sans Bengali, Hind Siliguri; ADR 0043), production is not ready without Raqm, Tesseract reads the words back in CI (UT-RND-005, E2E-AD-006); RENDERER_VERSION 2.
- 2026-12-29 P5-02 done: AI text and ad words may repeat a phone number, link or email address from the facts, in any spelling; any other is refused; RULESET_VERSION 2. `Facts.contacts` waits for P5-06.
- 2026-12-29 the user answered P8-15 (what is open: P8.md): 119 approved cases are in the catalogue with tagged tests, the baseline went from 90 to 11 files; new tasks P5-17 (hidden text), P5-18 (small photos) and P5-19 (no inline styles); the nine cases for notifications and reports followed (P4-13, P4-14 done).
