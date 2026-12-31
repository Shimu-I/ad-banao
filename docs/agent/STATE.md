# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P5 (the user starts each task). P0-P4 have no open row; what they still need is in P8-14 (deploy branch), P8-15 (people) and P8-16 (the baseline)
active: none; P2-01..15, P3-01..14, P3-18, P4-01, P4-02, P4-03, P4-04, P4-05, P4-06, P4-07, P4-08, P4-09, P4-10, P4-11, P4-12, P4-13, P4-14, P5-01, P5-02, P5-03, P5-04, P5-05, P5-06, P5-07, P5-08, P5-09, P5-10, P5-11, P5-12, P5-13, P5-14, P5-15, P7-01, P7-04 done on agent/work (draft PR #203)
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges. Pushes are held: commit locally, push once per phase when the user says so
last_green: 2027-01-01 backend suites (PostgreSQL 18 and SQLite), full gate, verify-e2e on local APIs PASS; verify-security PASS but for Trivy, ZAP and the image check, which need Docker (CI only)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: P5-16 (needs the user's yes first: a model and runtime over 1 MB), then the P5 rows of TASKS.md from top to bottom (order and reasons: P5.md). Do not merge PR #203 before P8-05 is rehearsed: a merge deploys and runs 0014+ on production; after the user merges, check the deploy branch (P8-14)

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore),
  recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2027-01-01 P5-15 done (committed, not pushed): `VariantService` (ADR 0054, migration 0060): one job plans, backgrounds and draws three ads for a brief; page `/briefs/<id>`; a pick is version 1 with `design_spec_id`; `variants.discard` deletes the rest after a day; `ad_events` has `picked` and `regenerated`. Badge and contact in checks (`RULESET_VERSION` 4), API and editor.
- 2026-12-31 P5-14 done (committed, not pushed): nightly job `library.fill` (ADR 0053, migration 0059) paints tagged backgrounds from 20:00 UTC with what is left of the Cloudflare budgets; all paintings are counted for the site; `BackgroundService` uses them. On by default, `AI_LIBRARY_FILL=false` stops it. Not tried with the real painter (no key here).
- 2026-12-31 P5-13 done (committed, not pushed): `BackgroundService` (ADR 0052): library picture that fits, else a painting without writing (vision AI looks), else a drawing in the ad's colours. Painting itself untried here (no Cloudflare key). No page uses it yet (P5-15).
- 2026-12-31 P5-12 done (committed, not pushed): one price format on ad, editor and post text (ADR 0051), Bangla digits on Bangla ads, `RULESET_VERSION` 3; post texts for five platforms with limits (Instagram new, migration 0058), hashtags only from the seller's words. REG-004 and REG-044 fixed.
- 2026-12-31 P5-11 done (committed, not pushed): designed ads (app/rendering/compositor.py, ADR 0050): the 8 arrangements in 4 sizes with the plan's colours and fonts, scrim, shadow, cutouts with a soft edge; older ads look the same. `RENDERER_VERSION` 3, 33 new goldens (a person has to look, P8-15). REG-043 fixed. No page makes them yet; what P5-15 must add first is in LEFTOVERS.
