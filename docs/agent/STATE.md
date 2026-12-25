# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P2 (started 2026-12-24 at the user's request; P1 people items still open: P1-25, P1-29, P1-31; P0-07 user-owned)
active: P2-08 wip on agent/work (draft PR #203): only ad creation in the page is not a job yet
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges
last_green: 2026-12-25 make verify PASS (PostgreSQL 18 and SQLite), verify-e2e PASS on local APIs (newman 219, selenium 16+11); Trivy and ZAP only in CI (no Docker here)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: user decides on the E2E-AD-001 recorder (LEFTOVERS P2-08), then P2-09; account/notifications/reports routers need a task (LEFTOVERS P2-07); P1 exit gate (verify-security, evidence site) still owed

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore);
  domain/ai_background.py still imports Settings under TYPE_CHECKING, tagged TODO(P2-11). Recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-25 P2-08 mostly done: jobs table (0014), app/jobs queue + worker thread (PostgreSQL only; SQLite runs jobs inline), GET /jobs/{id}; 202 with `Prefer: respond-async`, else the ad as before (ADR 0019 proposed); create page polls for rewrites and AI backgrounds.
- 2026-12-25 P2-07 done: AuthService, ProfileService, AdminService, AdminStatsService; admin queries in repositories (admin_stats, admin_users, activity, reports, email_codes); auth.py and admin.py HTTP only (admin.py 934 -> 136 lines); DomainEvent.actor_id; User no longer reads settings; same OpenAPI and same answers.
- 2026-12-25 P2-06 done: CatalogueService (services/catalogue.py) for brands/products incl. logo/photo upload, readiness, generate-copy; name and duplicate-photo queries in repositories; screen/storage/AI between transactions; IntegrityError -> 409 prepared (API-BRAND-002); brands/products routers HTTP only.
- 2026-12-25 P2-05 done: AdService (app/services/ads.py) owns the ad use cases in short units of work on the request session; AI/render/storage run with no transaction open, saves check the content hash (409 if changed), `_record_edit` is the one approval reset; activity via events after commit (IT-UOW-002); rendering/drawing.py takes render_scene so domain no longer imports rendering (ADR 0018 proposed).
- 2026-12-25 P2-04 done: UserRepository/SessionRepository (users.py), Brand/Product/AdRepository (catalogue.py) with owner-scoped get/list and contains_eager; routers call them until services exist; ad list in <= 3 statements (IT-REPO-001, REG-007 fixed).
