# Architecture

How AdBanao is put together today, the target layout the refactor phases move towards, and the rules that keep the
layers apart. Decisions and their reasons are in [adr/](adr/README.md).

## System context

```mermaid
flowchart LR
    User([Seller]) --> App
    Admin([Admin]) --> App
    subgraph Render["One Docker service (Render free)"]
        App[FastAPI API<br/>+ React app at /]
    end
    App --> DB[(PostgreSQL<br/>Supabase free)]
    App --> LLM[Gemini, Groq, OpenRouter, Cloudflare<br/>ad words, photo check]
    App --> Img[Cloudflare FLUX<br/>optional backgrounds]
    App --> Mail[Gmail Apps Script, or SMTP, Mailjet, Brevo<br/>sign-up codes]
```

One image serves the API, the React app and the old static pages from the same address, so the sign-in cookie works
without CORS or a second service ([ADR 0008](adr/0008-production-base-and-early-deployment.md)). Photos are stored in
the database (`stored_files`) until a free bucket without a card is available.

## Technology

| Part | Choice | Notes |
| --- | --- | --- |
| Backend | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic, psycopg 3 | Exact versions in `backend/requirements.txt` |
| Images | Pillow | Server render is the final, verified image ([ADR 0001](adr/0001-ad-stored-as-layers.md)) |
| Passwords | scrypt (standard library) | No auth provider |
| Frontend | React 19, TypeScript 7, Vite 8, Tailwind CSS 4, TanStack Router and Query, React Hook Form + Zod, i18next | Exact versions in `web/package-lock.json`; Vite, not Next.js ([ADR 0005](adr/0005-vite-spa-frontend.md)) |
| Database | PostgreSQL 19 locally and in CI; SQLite for quick tests | Supabase in production |
| Hosting | Render (free, Docker, Singapore), Supabase (free, Singapore) | Both can pause when idle |
| CI | GitHub Actions | Render deploys a merge only after its checks pass |
| Quality | Ruff, mypy strict, import-linter, pytest, Vitest, Oxlint | See [08-testing.md](08-testing.md) |

## The main flow

```mermaid
sequenceDiagram
    actor U as Seller
    participant W as Web app
    participant A as API
    participant G as Generation + fact check
    participant R as Renderer
    participant V as Checks
    U->>W: Brand, product, photo
    W->>A: Save (validated, normalised)
    A->>A: Store photo bytes under their SHA-256
    U->>W: Create ad
    W->>A: POST /products/{id}/ads
    A->>G: Facts only, as quoted data
    G-->>A: Words (or labelled basic text)
    A->>R: Scene -> PNG
    U->>W: Edit, verify, approve
    W->>A: PATCH ad (new version, not approved yet)
    W->>A: POST verify -> check run
    W->>A: POST approve (refused unless the latest run is current and verified)
    W->>A: GET download (refused unless approved content matches)
```

## Ad status and approval

```mermaid
stateDiagram-v2
    [*] --> draft: ad created
    draft --> needs_fix: checks find issues
    draft --> verified: checks pass
    needs_fix --> verified: fixed and checked again
    verified --> approved: a person approves
    approved --> draft: any edit
    verified --> draft: any edit
    needs_fix --> draft: any edit
```

Every edit adds an ad version, and a check and an approval belong to one version. Only an approved current version can be
downloaded. The status is not stored: the view `v_ad_state` works it out from the current version's approval and latest
check run ([ADR 0031](adr/0031-check-runs-and-ad-state.md)). Going back to an earlier version copies it into a new one, which is a draft again
([ADR 0011](adr/0011-immutable-ad-versions.md), [ADR 0030](adr/0030-ad-versions-in-practice.md)).

## Code layout today

| Folder | What is in it |
| --- | --- |
| `backend/app/api/v1/` | Routers: auth, admin, brands, products, ads, health. The ads, brands, products, auth and admin routers are HTTP only (P2-05 to P2-07); account, notifications and reports still query the database themselves |
| `backend/app/services/` | Use cases on a unit of work: `ads.py` (AdService), `catalogue.py` (CatalogueService), `auth.py` (AuthService), `profile.py` (ProfileService), `account_data.py` (AccountDataService: backup, restore, account deletion), `notifications.py` (NotificationService), `reports.py` (ReportService), `admin.py` (AdminService), `admin_stats.py` (AdminStatsService), `uow.py`, `activity_log.py` (events after commit), `uploads.py`, `text_checks.py`, and the helpers behind them |
| `backend/app/jobs/` | `queue.py` (claim, heartbeat, retry on the `jobs` table) and `worker.py` (one thread started with the app on PostgreSQL); what a job does is in `services/ad_jobs.py` and, for the daily clean-up, `services/file_cleanup.py` |
| `backend/app/repositories/` | Owner-scoped queries with eager loading: users, sessions, brands, products, ads, emailed codes, notifications, problem reports, `account_data.py` (everything of one person, for backup and deletion); for admins only: `admin_stats.py` (read model behind the dashboard numbers), `admin_users.py`, `activity.py` |
| `backend/app/domain/` | Pure logic: normalising, grounding, generation, moderation, images, roles, security, records (Protocols) |
| `backend/app/providers/` | Network adapters: LLM (Gemini, Groq, OpenRouter, Cloudflare), AI backgrounds (Cloudflare), mail (Gmail Apps Script, SMTP, Mailjet, Brevo), vision (Cloudflare, Gemini) |
| `backend/app/rendering/` | Scene, layout, templates, backgrounds, fonts; `compositor.py` draws the arrangements of the playbook, `render.py` the older ads; `drawing.py` turns a saved scene into a PNG. `render()` returns the PNG and typed warnings (`photo_unreadable`, `background_unreadable`, `logo_unreadable`), which are also logged; any other fault is raised. `services/render_spec.py` publishes its constants, and a preview is the same picture scaled down ([ADR 0041](adr/0041-render-spec-and-server-previews.md)). One ad at a time is drawn inside requests (`AppResources.drawing_turn`) and one in the job worker |
| `backend/app/verification/` | The ad checks (price, claims, brand, integrity: the ad uses the product's own photo, which is stored and can be read, and the finished picture shows it, [ADR 0062](adr/0062-the-finished-picture-is-compared-with-the-photo.md); quality: whether its words can be read, measured while drawing, [ADR 0057](adr/0057-readability-is-measured-in-the-drawn-picture.md); the discount, the last day of the offer and the logo, [ADR 0058](adr/0058-rules-for-the-offer-and-the-logo.md)) and their repair (`repair.py`, [ADR 0059](adr/0059-repairs-are-tried-on-a-copy.md)); each a rule in `rules/` that the catalogue `check_rules` describes ([ADR 0056](adr/0056-rules-as-objects-the-catalogue-decides.md)) |
| `backend/app/storage/` | Photo storage: local folder, database, S3 (shown through signed links, [ADR 0035](adr/0035-signed-picture-links.md)) |
| `backend/app/db/` | Models, session, URL helper, audit log |
| `backend/app/core/` | Settings, logging, errors, request-id middleware |
| `backend/app/schemas/` | Request and response models |
| `backend/alembic/` | Migrations |
| `web/src/` | React app: `app/` (router, layout), `features/` (one folder per part of the product) and `shared/` (design system, API client, texts); `web/public/img` holds its photos |
| `scripts/` | Start, seed, check and test helpers (see `scripts/README.md`) |

## Target layout

The refactor phases (P2 to P4) move the code into this shape:

```text
backend/app/
  api/v1/        HTTP only: parse, call one service method, map the result. 5-15 lines per route.
  services/      Use cases. Own the unit of work and transactions. No HTTP types.
  domain/        Pure logic and types. No I/O, no SQLAlchemy, no FastAPI, no httpx.
  repositories/  SQLAlchemy queries, scoped to the workspace, eager loading, no business rules.
  db/            Models, session, naming convention, migration helpers.
  providers/     Adapters to the outside world (LLM, image, mail, storage), behind Protocols.
  ai/            Router, prompts, structured-output schemas, playbook loader.
  rendering/     Compositor: scene -> PNG. Pure given bytes in.
  jobs/          Postgres job queue and worker.
  core/          Settings, logging, errors, middleware, security headers.
web/src/
  app/           Router, providers, layout.
  features/<x>/  API hooks, components, routes and tests per feature (auth, brands, products, ads, editor, admin).
  shared/        Design system, generated API client, lib, i18n.
```

## Layer rules (checked by tools)

Decision record: [ADR 0009](adr/0009-layered-backend-and-import-contracts.md).

- Imports go one way: `api` -> `services` -> (`ai`, `rendering`, `jobs`, `repositories`, `providers`) -> `domain`.
- `domain` imports nothing outside `domain`: no SQLAlchemy, FastAPI, httpx, settings, database or providers. It reads
  records through the Protocols in `app/domain/records.py`.
- `import-linter` enforces both rules (`[tool.importlinter]` in `pyproject.toml`, run by `make lint` and CI). Today's
  exceptions are listed there, each with the task that removes it; the list may only shrink.
- Web features never import another feature's internals; they use `shared/` or the feature's `index.ts`. ESLint checks it
  (`web/eslint.config.js`, [ADR 0038](adr/0038-frontend-structure-and-eslint.md)).
- Network calls never happen inside an open database transaction; long AI calls run as jobs when the client asks (the create page does).
