# ADR 0015: One app factory; each app owns its engine, storage and AI providers

Status: proposed (2026-12-24, agent, task P2-01). Becomes accepted when the owner merges the P2-01 pull request.

## Context
Before P2-01, importing `app.db.session` created the database engine and `SessionLocal`, `app.storage.get_storage()` cached
one storage for the process, routers called `get_settings()` and `providers_from_settings()` on every request, and importing
`app.main` built the app. Tests therefore shared one hidden app per process, swapped behaviour by monkeypatching module
attributes (`app.api.v1.ads.providers_from_settings`), and depended on import order (`DATABASE_URL` set before the first import).
P2 moves logic into services and a unit of work, which need a single place that owns these resources.

## Decision
- `app/factory.py` has `create_app(settings, resources=None)`. Importing it has no side effects. `app/main.py` is the ASGI
  entry and the only module that builds an app at import time.
- `app/resources.py` defines `AppResources` (settings, engine, session factory, storage, AI providers) and
  `build_resources(settings, engine=None)`. Building opens no connection.
- The lifespan builds the resources when none were given, keeps them on `app.state.resources` and disposes the engine at
  shutdown. Resources passed to `create_app` belong to the caller (tests), and the lifespan leaves their engine alone.
  `app.state.settings` is set when the app is built, because the middleware needs settings before start-up.
- Request dependencies read only `request.app.state`: `get_db` (app/db/session.py) and `get_app_settings`, `get_storage`,
  `get_ai_providers` (app/api/v1/deps.py), with the aliases `RequestSettings`, `FileStorage`, `AiProviders`. Routes that need
  more than one of them take `Resources` (`RouteResources`), which is built from the single dependencies, so overriding one
  of them still reaches every route. This also keeps routes within the 5-argument lint limit.
- `app/api/registry.py` lists the routers and their prefixes; the factory calls `include_routers`. Routers are mounted when
  the app is built, not in the lifespan, so the OpenAPI document exists without starting the app.
- The command line (`app/cli.py`) and `scripts/setup_admin.py` build their own engine from settings.
- Tests: `tests.support.plugin.shared_engine()` is the one engine of a run (an in-memory SQLite database lives on one
  connection, REG-010). `make_app()` builds an app on it, and `use_ai_providers(app, monkeypatch, [...])` replaces the
  providers for one test through `dependency_overrides`. Test apps override `get_app_settings` with the live `get_settings`,
  so fixtures that change the environment after an app is built (`mail_sink`, `setenv` + `cache_clear`) still apply.

## Alternatives
- Build every resource eagerly in `create_app`: simpler, but an app object would hold a pool before it serves anything, and
  the AC asks for lifespan ownership. Injection covers the tests that never start the lifespan.
- Keep `lru_cache` singletons and only add `dependency_overrides` in tests: no import-time engine change, and tests would
  still share hidden state across apps.
- One `app.state` attribute per resource: two places could disagree. One frozen `AppResources` cannot.

## Consequences
- Several apps can live in one process with different settings and databases (tests, a future worker in P2-08).
- Routers no longer read settings themselves. Two readers remain, each tagged for its task: `User.needs_email_verification`
  (app/db/models.py, reads `get_settings()`, moves into AuthService in P2-07) and `app/domain/ai_background.py` (P2-11).
- The test-only live-settings override should go when fixtures build `Settings` explicitly (P2-02 settings groups).
