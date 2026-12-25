# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P2 (started 2026-12-24 at the user's request; P1 people items still open: P1-25, P1-29, P1-31; P0-07 user-owned)
active: P2-01..14 done on agent/work (draft PR #203); next: P2 exit gate review
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges
last_green: 2026-12-25 make verify PASS (PostgreSQL 18 and SQLite), verify-e2e PASS on local APIs (newman 219, selenium 16+11); Trivy and ZAP only in CI (no Docker here)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: P2 exit gate; account/notifications/reports routers need a task (LEFTOVERS P2-07); P1 exit gate (verify-security, evidence site) still owed

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore),
  recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-25 P2-14 done: error envelope everywhere, cursor pages on six lists (admin Users and Activity keep numbered pages, user decision), operation ids, catalogue enums in schemas, tests/contract/openapi.json with `make openapi` (ADR 0023 proposed); the last due P2 cases (API-FUZZ-002, UT-GRD-010, PM-SEC-003/004); fixed REG-030 (fact numbers taken for a phone), REG-031 (NUL character gave 500).
- 2026-12-25 P2-13 done: /health/ready (database, storage, Raqm reported), access line with route, duration and user id, optional Sentry without values (ADR 0022 proposed), 10 s connect limit; fixed REG-027 (error line without request id), REG-028 (statement values in logs), REG-029 (query strings in the container log).
- 2026-12-25 P2-12 checked again (built 2026-12-21, #165): every unsafe API route refuses a signed-in request without the token; fixed: the answer to an unexpected error (500) had none of the security headers.
- 2026-12-25 P2-11 done: app/ai router (chains, daily budget, health, schema + one repair call) behind generate_copy and the photo check; OpenRouter and Cloudflare adapters; background call in app/providers; domain has no ignored imports; privacy page says photos may be checked by an AI (ADR 0021 proposed).
- 2026-12-25 P2-10 done: render() -> RenderResult(png, warnings) with typed, logged warnings; other faults raised; _RENDER_LOCK replaced by AppResources.drawing_turn for requests; renderer and layout split up, same pixels; Raqm logged at start-up; an unreadable photo fails the ad check (user decision).
