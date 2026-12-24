# STATE (keep under 25 lines; overwrite, do not append history beyond 5 log lines)

phase: P2 (started 2026-12-24 at the user's request; P1 people items still open: P1-25, P1-29, P1-31; P0-07 user-owned)
active: P2-01..05 done on agent/work (draft PR #203); next P2-06 CatalogueService
branch: agent/work -> draft PR into step-01-repo-setup (CLAUDE.md HARD RULE); the user merges
last_green: 2026-12-19 verify-e2e PASS on compose (newman 219, selenium 13+11); make verify: see reports/summary.md (golden test red until P1-31)
plan: local first (ADR 0013): P0-P7 on the local stack, go live once in P8; only agent/work is pushed; the user merges its draft PR (Render deploys after CI passes)
next: P2-06/07 (services on request_units like AdService, ADR 0018); P1 exit gate (verify-security, evidence site) still owed

## notes (current task only)
- Unfinished parts of done tasks: docs/agent/LEFTOVERS.md.
- lint-imports runs from the repo root with PYTHONPATH=backend; pre-commit runs make verify-fast (P1-09).
- Linux: venv/ (py3.12); web via scripts/web_linux.sh; make works here (picks venv/): `make verify-fast ARGS="--web $HOME/.cache/adbanao-web-linux/web"`. Windows: the Makefile picks .venv/Scripts/python.exe.
- P1-03: domain reads records through Protocols in app/domain/records.py (ProductRecord, BrandRecord, BlobStore);
  domain/ai_background.py still imports Settings under TYPE_CHECKING, tagged TODO(P2-11). Recorded in ADR 0009.
- Postgres suite green again 2026-12-18 (make verify with Docker).
- Selenium stack for tests/e2e: :8001 (APP_ENV=test, mail sink, e2e admin); verify-e2e starts local stacks without Docker.

## log (last 5)
- 2026-12-25 P2-05 done: AdService (app/services/ads.py) owns the ad use cases in short units of work on the request session; AI/render/storage run with no transaction open, saves check the content hash (409 if changed), `_record_edit` is the one approval reset; activity via events after commit (IT-UOW-002); rendering/drawing.py takes render_scene so domain no longer imports rendering (ADR 0018 proposed).
- 2026-12-25 P2-04 done: UserRepository/SessionRepository (users.py), Brand/Product/AdRepository (catalogue.py) with owner-scoped get/list and contains_eager; routers call them until services exist; ad list in <= 3 statements (IT-REPO-001, REG-007 fixed).
- 2026-12-25 P2-03 done: AppError hierarchy (Error-suffixed per N818) + one handler, same body; ~95 router HTTPExceptions converted; Repository[T]; UnitOfWork (rollback unless committed, events after commit); IT-UOW-001 passes; ADR 0017 proposed.
- 2026-12-24 P2-02 done: Settings = app/database/storage/ai/mail/auth groups (prefixed env, old names via AliasChoices, flat-name fallback hidden from mypy; ADR 0016 proposed); app/domain/catalog.py StrEnums replace literals and ROLE_*; schema Literals wait for P2-14.
- 2026-12-24 P2-01 done: app/factory.py create_app(settings, resources); lifespan builds engine/sessions/storage/providers on app.state.resources (ADR 0015, proposed); deps read request.app.state; app/main.py is the only import-time app; tests use plugin shared_engine/make_app/use_ai_providers; no catalogue case for wiring (rows proposed in PR).
