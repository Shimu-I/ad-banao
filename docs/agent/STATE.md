# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P4 (started 2026-12-27 at the user's request); P3 (started 2026-12-25 at the user's request, before PR #203 is merged; P2 exit gate passes except the deploy branch check; P1 people items still open: P1-25, P1-29, P1-31; P0-07 user-owned)
active: P4-07 (wip: reducer, undo, keys and autosave done; next the page moves into features/editor); P2-01..15, P3-01..14, P3-18, P4-01, P4-02, P4-03, P4-04, P4-05, P4-06, P7-01, P7-04 done on agent/work (draft PR #203)
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges
last_green: 2026-12-27 backend suites (PostgreSQL 18 and SQLite), full gate, verify-e2e on local APIs and verify-security PASS; Trivy and ZAP only in CI (no Docker here)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: finish P4-07, then P4-08 (every P3 task is done or skipped; the P3 exit gate still needs the deploy branch check). Do not merge PR #203 before P8-05 is rehearsed: a merge deploys and runs 0014+ on production; after the user merges: check the deploy branch is green; P1 exit gate (verify-security, evidence site) still owed

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore),
  recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-28 P4-07 first part: editorReducer in features/editor (UT-WEB-001), 50 undo steps, Ctrl+Z/Y, arrows 1%/10%, Delete hides, autosave after 1.5 s and on leaving; ADR 0042 proposed.
- 2026-12-27 P4-06 done: GET /render/spec, POST /render/preview (same canvas as the file, scaled to 600 px); the create page shows the server's picture under see-through handles; constants and background JPGs left web/; ADR 0041 proposed. Bangla letters show as boxes, with a notice, until P5-05.
- 2026-12-27 P4-05 done: the home page is features/home (components with CSS modules, design tokens, en and bn); legacy home.css, home.html and pages/home are gone; the old pages share legacy/shell.css, which leaves with them.
- 2026-12-27 P4-04 done: /signin, /signup, /verify-email, forgot, reset and admin sign-in in features/auth (RHF + Zod); route guards on one `me` query; a 401 anywhere leads to sign-in and back; window.AdBanaoAuth, the iframe and src/lib are gone; ADR 0040 proposed.
- 2026-12-27 P4-03 done: tokens for light and dark, 14 components on native elements, self-hosted DM Sans and Noto Sans Bengali (two OFL packages under 1 MB), axe and contrast tests, ADR 0039 proposed; no page uses them yet.
