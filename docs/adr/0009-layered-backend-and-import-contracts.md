# ADR 0009: A layered backend, enforced by import contracts

Status: accepted (2026-12-16). Recorded from the agreed refactor plan (tasks P1-04, P2-01 to P2-07, P2-11).

## Context
The backend grew route by route. Routers in `app/api/v1/` parse the request, run SQL, apply business rules, call AI
services and commit, all in one function (some are over 100 lines). That makes the rules hard to test without HTTP and a
database, lets network calls happen inside open transactions, and lets any module import any other. The product promises
(photo and price never touched by AI, approval per version, grounding, fallbacks, tenant isolation) need to live in code
that can be read and tested on its own. A rule that is only written down drifts; it has to be checked by a tool.

## Decision
- The backend has these layers, and imports point one way:
  `api` -> `services` -> (`ai`, `rendering`, `jobs`, `repositories`, `providers`) -> `domain`.
  - `api/v1`: HTTP only. Parse, call one service method, map the result; 5 to 15 lines per route.
  - `services`: use cases. Own the unit of work and the transaction; no FastAPI or Starlette types.
  - `repositories`: SQLAlchemy queries, scoped to the workspace (ADR 0010), eager loading, no business rules.
  - `providers`: adapters to outside services (LLM, image, mail, storage) behind Protocols.
  - `domain`: pure logic and types. No SQLAlchemy, FastAPI, httpx, settings, database, storage or providers. It reads
    records through Protocols (`app/domain/records.py`).
- Side effects (database, network, clock, randomness) are injected, so services are tested with fakes.
- No network I/O while a transaction is open; long AI work runs as a job (ADR 0012).
- `import-linter` enforces two contracts, configured in `pyproject.toml` and run by `make lint` and CI: a layers contract
  in the order above, and "domain is pure", which forbids the framework, network and adapter packages listed there.
- Existing violations are listed as `ignore_imports`, each with the task that removes it. The list may only shrink;
  import-linter fails on an ignore that no longer matches. At the time of writing:
  - `app.domain.ads -> app.rendering.*`, until P2-05 moves rendering calls into `AdService`.
  - `app.domain.ai_background -> app.core.config` and `-> httpx`, until P2-11 moves the Cloudflare call into a provider
    adapter (the settings import under `TYPE_CHECKING` goes with it).
- The web app follows the same idea: features never import another feature's internals, only `shared/` or the feature's
  `index.ts` (ESLint boundaries, P4).

## Alternatives
- **Keep logic in routers, add tests through HTTP only.** Works for a small app, but every rule test needs a database
  and a client, and nothing stops the next route from mixing concerns again.
- **Hexagonal architecture with ports for everything.** Cleaner on paper; too much ceremony for a student team and a
  small codebase. Protocols are used only where a real second implementation or a fake exists.
- **Rules in a style guide and code review only.** Reviews miss imports; a contract in CI does not.
- **Ruff's banned-import rules instead of import-linter.** They ban modules per file pattern but cannot express layer
  order or indirect imports; import-linter can, and it is a small dev-only dependency.

## Consequences
- Domain rules can be tested in milliseconds with no database or network, which the 95% domain coverage gate relies on.
- Routers become short and uniform; error mapping lives in one place (P2-03).
- More files and indirection: a feature touches a router, a service, a repository and sometimes a provider.
- Update 2026-12-25 (P2-11): the last ignored imports are gone; the Cloudflare call is in `app/providers/backgrounds.py`.
- Moving existing code is a series of refactors (P2-01 to P2-07, P2-11); each removes its own ignore entries.
- Dev dependency: `import-linter` (BSD-2) with `grimp` (2 MB compiled wheel), approved by the owner on 2026-12-16.
