# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P2 (started 2026-12-24 at the user's request; P1 people items still open: P1-25, P1-29, P1-31; P0-07 user-owned)
active: P2-01, P2-02 done on agent/work (draft PR #203); next P2-03 unit of work + errors
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges
last_green: 2026-12-19 verify-e2e PASS on compose (newman 219, selenium 13+11); make verify: see reports/summary.md (golden test red until P1-31)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; no direct pushes to step-01-repo-setup; open a PR instead (Render deploys it after CI passes)
next: P2-03 (UoW/errors), then P2-04 repositories; P1 exit gate (verify-security, evidence site) still owed

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore);
  domain/ai_background.py still imports Settings under TYPE_CHECKING, tagged TODO(P2-11). Recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-24 P2-02 done: Settings = app/database/storage/ai/mail/auth groups (prefixed env, old names via AliasChoices, flat-name fallback hidden from mypy; ADR 0016 proposed); app/domain/catalog.py StrEnums replace literals and ROLE_*; schema Literals wait for P2-14.
- 2026-12-24 P2-01 done: app/factory.py create_app(settings, resources); lifespan builds engine/sessions/storage/providers on app.state.resources (ADR 0015, proposed); deps read request.app.state; app/main.py is the only import-time app; tests use plugin shared_engine/make_app/use_ai_providers; no catalogue case for wiring (rows proposed in PR).
- 2026-12-24 Plan updated to the repo (ADR 0014): Supabase/Gmail replace Neon/Brevo in P3/P7/P8 rows and phase files; storage target Supabase Storage (proposed, owner to confirm); P3-15..17 skip (cut by the owner).
- 2026-12-24 Ledger reconciled with the repo: P2-12 done; P4-04/05/10/12, P7-01/03/09 wip; new rows P4-13 (notifications), P4-14 (problem reports); details in LEFTOVERS.md.
- 2026-12-19 P1-28 done: Prettier 3.10.3 approved by the user (web/.prettierrc.json, width 120); web/src formatted, legacy included (visual-match 0 px diff); `web format` step in verify (LINT-WEB-010); traceability static scan reads titles on the line after `it(`; web_linux.sh format. P1 traceability 222/222.
