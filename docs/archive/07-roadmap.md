# Roadmap: 37 small goals

One goal per pull request. For what is finished today, see [PROGRESS.md](PROGRESS.md).

Each goal is one pull request with one purpose. Status: ✅ done and merged, 🟡 partly done, ⏭ next, ⬜ not started.

## Milestone M0: Foundation (F)

| ID | Goal (one small purpose) | Done when | Status |
| --- | --- | --- | --- |
| F1 | Repository and documents | README, contributing guide and overview exist | ✅ |
| F2 | Backend skeleton and database models | App starts, five models defined | ✅ (tests pass in CI) |
| F3 | Product and brand profiles | Create, edit, archive, upload photo, readiness report | ✅ (API tests pass in CI) |
| F4 | Grounded description and ad text | One route returns description, headline, tagline, button, with fact check and fallback | ✅ (route tests pass in CI, no real AI call) |
| F5 | Developer environment and quality gates | `make setup`, `make test`, `make lint` work on Linux. Ruff, mypy, pre-commit and GitHub Actions run on every pull request. Default branch is `main` and protected. Files in the planned structure | 🟡 Files and config are in place: Makefile, pyproject, pre-commit, CI workflow, templates, decision records, and the code is moved into the planned folders (lint and 245 tests pass here). GitHub Actions ran it on 2026-11-21: lint passes, 289 tests pass, mypy reported one finding (fixed). **Not yet run by you:** `make setup` and the pre-commit hooks. Branch protection not yet set |
| F6 | Run everything for real | All tests pass on your machine and in CI. Failures fixed. Your checklist ticked | 🟡 CI passes, and the owner's machine passed on 2026-11-22 (SQLite, fake AI). PostgreSQL 16 in Docker also passed (01:27). Still to do: a real Gemini or Groq key and a hosted database |
| F7 | Database migrations | Alembic creates and upgrades the schema. Local Postgres via Docker Compose. `key_features` column delivered as a migration | ✅ (PR #9; `make migrate`; a test checks the migration matches the models) |
| F8 | API foundations | `/api/v1` prefix, one error format with request IDs, structured logging, Gemini model name and keys as settings, health checks for database and providers | ✅ Request ids, one error format (`detail`, `code`, `request_id`), structured logging, model names as settings, `/health/providers` and the `/api/v1` prefix are done ([28-api-conventions.md](28-api-conventions.md)). Still to do (F8.1): try the model names with a real key |
| F9 | Authentication and ownership | Sign up and sign in. Every brand and product belongs to a user. A test proves one user cannot see another's data | ✅ Accounts (PR #9) and ownership: every brand belongs to a user, products and ads through the brand, every route is checked, and tests with three users prove nobody can see or change another's data. Password reset by email is not done and moves to a later goal |

## Milestone M5: Production base (P) (next, before the ad engine)

Added 2026-11-25 after the faculty asked for React, PostgreSQL and early deployment. Full reasoning, options and decisions: [27-production-plan.md](27-production-plan.md). Order: F8, P1 to P7, U1, P9, P10. P8 is the existing goal U1. The old goals S2 and S3 became P4, P6 and P7.

| ID | Goal | Done when | Status |
| --- | --- | --- | --- |
| P1 | Decisions and ADR 0008 | Owner picks hosting, domain and storage; ADR 0008 accepted | ⬜ |
| P2 | Default branch `main`, protected | Branch renamed, pull requests required, CI must pass (owner only) | ⬜ |
| P3 | PostgreSQL everywhere | CI runs the whole suite on a PostgreSQL service, Compose is the default developer database, migrations proven on PostgreSQL | ✅ (PRs #72 and the default-database PR: suite, migrations, browser tests and start script all pass on PostgreSQL 16 in CI. Not yet run by the owner on their PC) |
| P4 | Make the API deployable | Dockerfile, pinned dependencies with a lock file, settings for the API address and origin, migrations as a release step, production admin command documented, health check | ✅ ([29](29-deploying-the-api.md)); production admin command still to document |
| P5 | Object storage for photos | Storage interface with local, database and S3-compatible (R2) implementations; uploads survive a restart | ✅ code and moto (fake S3) test ([29](29-deploying-the-api.md)); photos in the database online until a bucket is possible (no card for R2, 2026-12-03) |
| P6 | First live deployment | Neon, the API container and Cloudflare Pages online with today's features; sign up, sign in, profile and admin work on the live address | 🟡 Live at https://adbanao.onrender.com on Render (Docker) with Neon (2026-12-04): the home page loads for the owner. Sign-up, sign-in, profile, photo upload and admin on the live address are not yet tried. No Cloudflare Pages: the API serves the pages |
| P7 | Automatic deployment | Merge to the deploy branch migrates, deploys and smoke-tests the live address; rollback tried once | ⬜ Configured (`autoDeployTrigger: checksPass` in `render.yaml`, CI now also runs on the deploy branch), but no merge has gone live by itself yet, and there is no smoke test after deploy |
| P9 | Move the pages to React | Sign in, profile, home, dashboard, create page with guide, admin, one pull request each; old HTML removed; browser tests moved | 🟡 Home page done (2026-12-04, served at `/next/`); the interactive demo, sign in, profile, dashboard, create, admin are not moved yet |
| P10 | Production hardening | Rate limits, password reset by email, security headers, Sentry, request ids, dependency audits, nightly backup with a tried restore | ⬜ |
| P11 | Staging and tagged releases | Second environment and version tags, started when real users exist | ⬜ |

## Milestone M6: Faculty review on 17 Dec 2026 (T)

Added 2026-12-04. The faculty wants about half of the work shown on **17 December 2026** and wants to see testing on request: unit, integration (optional), API, Selenium and Postman. Details and the evidence map: [31-testing.md](31-testing.md). What "50%" means is still to be agreed with the faculty (see [FACULTY_SUGGESTIONS.md](FACULTY_SUGGESTIONS.md)).

| ID | Goal | Done when | Status |
| --- | --- | --- | --- |
| T1 | Testing guide and live evidence | `docs/31-testing.md` maps every test type to what exists, how to run it and where CI runs it; one command prints a test report | 🟡 Guide written 2026-12-04 from what exists; the one-command report is not built |
| T2 | Postman collection | A Postman collection of the API (sign up, sign in, brands, products, errors, health) that runs in CI with Newman and can be pointed at the live address | ⬜ |
| T3 | Selenium browser tests | Sign-up, sign-in, profile and sign-out run with Selenium in CI (the existing Playwright tests stay) | ⬜ |
| T4 | Live smoke test after each deploy | After a deploy, a script checks the live address (health, pages, sign-up and sign-in with a throwaway user) and fails loudly | ⬜ |

## Milestone M1: Ad engine (A)

Approach decided 2026-11-24 ([ADR 0007](adr/0007-ad-engine-ai-designer.md)): Pillow renders templates, a text AI proposes the design as a scene, our code validates it first. The AI designer is built after A4. Order: F8, A1 to A4, the AI designer, A5 to A7.

| ID | Goal | Done when | Status |
| --- | --- | --- | --- |
| A1 | Scene (layers) schema | Scene JSON validated. Bad scenes rejected with clear messages. Content hash function exists | ⬜ |
| A2 | Fonts and text fitting | Bangla and English fonts bundled. Text fits its box (shrink, wrap, or warn). Bangla letters shape correctly (Raqm) | ⬜ |
| A3 | Renderer: one template, one size | A square ad renders from a scene. Original photo untouched (hash test) | ⬜ |
| A4 | Templates and sizes | Three templates, three sizes (square post, story, banner). Auto layout places photo, text, price badge and logo | ⬜ |
| A5 | Ad entity, versions and storage | Ads and versions saved. Storage interface with local and S3 implementations | ⬜ |
| A6 | Ad editing API | Patch layers, undo, redo. Every edit makes a version and clears approval | ⬜ |
| A7 | Resize, switch template, replace photo | Each re-runs layout and keeps the user's text. Replaced photo is hashed and compared with the product | ⬜ |

## Milestone M2: Verification (V)

| ID | Goal | Done when | Status |
| --- | --- | --- | --- |
| V1 | Verify prices and details | Every price, discount and unit in the ad and text matches the product. Equivalent formats are not flagged | ⬜ |
| V2 | Verify text with OCR | Rendered image read by Tesseract and compared with known layer text. Empty read gives "Cannot verify" | ⬜ |
| V3 | Verify unsupported claims | Rules first, optional AI second. Negation and outside-knowledge cases give "Cannot verify" | ⬜ |
| V4 | Verify brand and photo integrity | Colors, logo placement, contrast, and photo hash checked | ⬜ |
| V5 | Reports and one-click fixes | One report per version. Worst result wins. Fixes available for the common issues | ⬜ |
| V6 | Approval and export | Approval stored against the content hash. Export blocked unless approved and unmodified. Image and report downloadable | ⬜ |

## Milestone M3: Interface (U)

| ID | Goal | Done when | Status |
| --- | --- | --- | --- |
| U1 | Frontend scaffold (scheduled as P8, after P7) | Vite, React, TypeScript, Tailwind, shadcn/ui, routing, light and dark theme, English and Bangla switch, generated API client, CI job | 🟡 Scaffold merged-ready 2026-12-04 (React 19, TypeScript 7, Vite 8, Tailwind 4, TanStack Router, i18n, tests, CI job, `/next/`); generated API client and shadcn components still to add. See [32-tech-stack.md](32-tech-stack.md) |
| U2 | **Engaging home page** | Hero with live demo, before and after editing slider, how-it-works, features, trust section, call to action. Fast and accessible (details in section 14) | 🟡 Page added as static HTML in `frontend/index.html` (owner's design, images moved to files). Still to do: speed and accessibility audit, move to React |
| U3 | Sign-in screens and app shell | Sign up, sign in, dashboard with brands and products | 🟡 Sign-in and sign-up screens work against the real API, plus a profile page. Dashboard not started |
| U4 | Screen 1: Details | Guided form with examples, draft saving, photo upload, missing-data guidance | ⬜ |
| U5 | Screen 2: Generate | Progress states, review and edit generated text, basic-text label, retry | ⬜ |
| U6 | Screen 3: Editor | Konva canvas, layer panel, toolbar, undo and redo, size and template switch, photo replace | ⬜ |
| U7 | Check panel | Green, yellow, red cards with reasons, one-click fixes, override with reason | ⬜ |
| U8 | Screen 4: Approve and export | Approval, export, report download | ⬜ |
| U9 | Polish: accessibility, mobile, Bangla | Keyboard use, AA contrast, phone layouts, Bangla review | ⬜ |
| U10 | End-to-end tests | Full user journey runs in Playwright in CI | ⬜ |
| U11 | Admin console | Roles, suspension, activity log, admin page (light/dark, desktop/phone), CSV, tests in CI | 🟡 in review (docs/22-admin.md) |

## Milestone M4: Ship (S)

| ID | Goal | Done when | Status |
| --- | --- | --- | --- |
| S1 | Evaluation | 30 to 50 test ads with injected errors. Results table with catches, misses, false alarms, "Cannot verify" rate, review-time comparison | ⬜ |
| S4 | Security and resilience review | Checklist in [security and legal](11-security-and-legal.md) complete. Rate limits, backups, dependency audit | ⬜ |
| S5 | Documentation and release | User guide, runbook, demo script, name and domain check, `v1.0.0` tag | ⬜ |

## Mapping from the original 14 steps

| Original step | New goals |
| --- | --- |
| 1 Repo setup | F1 |
| 2 Backend skeleton | F2 |
| 3 Profiles | F3 |
| 4 Generation | F4 |
| 5 Ad design and renderer | A1 to A4 |
| 6 Editing API | A5 to A7 |
| 7 to 10 Verification | V1 to V4 |
| 11 Reports, approval, export | V5, V6 |
| 12 Frontend | U1 to U11 |
| 13 Evaluation | S1 |
| 14 Deployment and docs | P4, P6, P7 (was S2, S3), S4, S5 |
| New | F5 to F9 (professional foundations), P1 to P11 (production base) |

## Dependencies

```mermaid
flowchart LR
    F4 --> F5 --> F6 --> F7 --> F8 --> F9
    F8 --> A1
    A1 --> A2 --> A3 --> A4
    F7 --> A5
    A3 --> A5 --> A6 --> A7
    A4 --> V1
    A6 --> V1
    V1 --> V2 --> V3 --> V4 --> V5 --> V6
    F5 --> U1 --> U2
    F9 --> U3
    U1 --> U3 --> U4 --> U5
    A6 --> U6
    V5 --> U7
    V6 --> U8
    U5 --> U6 --> U7 --> U8 --> U9 --> U10
    U10 --> S1 --> S4 --> S5
    F8 --> P4
    P1 --> P2 --> P3 --> P4 --> P5 --> P6 --> P7 --> U1
    U1 --> P9 --> P10 --> P11
```

Note: U1 and U2 (scaffold and home page) can start right after F5, in parallel with the backend goals. That gives you something visual early, which is good for faculty demos and motivation. The rule "one goal at a time" still holds: we only choose the order.
