# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P5 (the user starts each task). P0-P4 have no open row; what they still need is in P8-14 (deploy branch), P8-15 (people) and P8-16 (the baseline)
active: none; P2-01..15, P3-01..14, P3-18, P4-01, P4-02, P4-03, P4-04, P4-05, P4-06, P4-07, P4-08, P4-09, P4-10, P4-11, P4-12, P4-13, P4-14, P5-01, P5-02, P5-03, P5-04, P5-05, P5-06, P5-07, P5-08, P5-09, P5-10, P5-11, P5-12, P5-13, P5-14, P5-15, P5-16, P5-17, P5-18, P5-19, P7-01, P7-04 done on agent/work (draft PR #203)
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges. Pushes are held: commit locally, push once per phase when the user says so
last_green: 2027-01-01 backend suites (PostgreSQL 18 and SQLite), full gate, verify-e2e on local APIs PASS; verify-security PASS but for Trivy, ZAP and the image check, which need Docker (CI only)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: P5 has no open row; the user wants it pushed on a branch of its own, `agent/p5-creative-engine` (2027-01-01), with ZAP run there. Then P6: ask the user for the API keys (P6-06), start P6-01; P6-11 (clean shapes) before P6-12. Do not merge PR #203 before P8-05 is rehearsed: a merge deploys and runs 0014+ on production; after the user merges, check the deploy branch (P8-14)

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore),
  recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2027-01-01 P5-19 done (committed, not pushed): `style-src` has no `'unsafe-inline'`; the style block of index.html is allowed by its hash. A real browser opened every page in both languages and themes with nothing refused (tests/e2e/test_page_policy.py), and every browser test now checks that. ZAP waits for the push.
- 2027-01-01 P5-18 done (committed, not pushed): a product photo under 320 px is refused (`too_small`), 320 to 599 px gets `low_resolution` (UT-IMG-006 as approved, REG-047); products and create page say in both languages to send the original photo.
- 2027-01-01 P5-17 done (committed, not pushed): a hidden added text is saved (`hidden` in `layout.extras`), not drawn, and checked when it is shown (REG-045). The filter for rude words reads added texts too (REG-046).
- 2027-01-01 P5-16 done (committed, not pushed): "Remove background" with u2netp in the browser (ADR 0055, migration 0061); the server uses only the outline and cuts the stored photo; `cutout` on an ad switches it. On by default in a build. A 2 GB phone and a real graphics card: P8-13.
- 2027-01-01 P5-15 done (committed, not pushed): `VariantService` (ADR 0054, migration 0060): one job plans, backgrounds and draws three ads for a brief; page `/briefs/<id>`; a pick is version 1 with `design_spec_id`; `variants.discard` deletes the rest after a day; `ad_events` has `picked` and `regenerated`. Badge and contact in checks (`RULESET_VERSION` 4), API and editor.
