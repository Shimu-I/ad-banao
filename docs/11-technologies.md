# Technologies and libraries

Every tool, library and outside service AdBanao uses, what it does here, and the design or engineering decision behind
it. Versions are in `backend/requirements.in`, `backend/requirements.txt` (exact, hash-pinned) and `web/package.json`
(`web/package-lock.json`). Wider decisions: [adr/](adr/README.md). Features end to end: [features/](features/README.md).

All paid options were rejected on purpose: the product runs on free tiers with no card ([07-operations.md](07-operations.md#costs)).

## Backend (Python 3.12)

| Library | Purpose in AdBanao | Decision |
| --- | --- | --- |
| FastAPI | The HTTP API under `/api/v1`; request and response checking; the OpenAPI document that Schemathesis tests | Typed routes and automatic OpenAPI; small and fast on a free 512 MB host |
| Uvicorn | Runs the API | Standard server for FastAPI |
| Pydantic 2, pydantic-settings | Request and response models (`app/schemas/`); settings read from environment variables (`app/core/config.py`) | One source for validation; unsafe production settings stop the start |
| SQLAlchemy 2 | Tables and queries (`app/db/models.py`, `app/services/`) | Parameterised queries only, which closes SQL injection |
| Alembic | Database migrations `0001`..`0013` (`backend/alembic/versions/`) | Every schema change is a reviewed file; CI runs them all on SQLite and PostgreSQL |
| psycopg 3 | PostgreSQL driver | Works with Supabase and with the PostgreSQL 19 used in CI |
| Raqm, FriBidi (system packages in the image) | Join Bangla letters into the right shapes when Pillow draws them | Without them Bangla is wrong, so production is then not ready ([ADR 0043](adr/0043-one-text-two-fonts.md)) |
| DM Sans, Noto Sans Bengali, Hind Siliguri (files in `app/rendering/fonts/`) | The words on an ad | SIL Open Font License; bundled, so an ad looks the same everywhere |
| python-multipart | Reads uploaded files (logos, photos, backup ZIPs) | Needed by FastAPI for forms and files |
| **Pillow** | Checks uploads (real image? size? pixel limit), reads photos, and **draws the final ad** (photo, logo, text, blur, shadow) in `app/domain/images.py`, `app/providers/vision.py`, `app/rendering/render.py` | The server-drawn image is the verified one ([ADR 0001](adr/0001-ad-stored-as-layers.md)). Alternatives need system programs or lack text drawing; see below |
| httpx | Calls to Gemini, Groq, Cloudflare and the mail script over HTTPS | One client for every provider; tests fake it |
| boto3 | S3-compatible storage, optional (`STORAGE_BACKEND=s3`) | Photos move to a free bucket at go-live (`python -m app.cli copy-files`); until then the live site stores them in the database |
| email-validator (+ dnspython) | Sign-up address syntax and MX lookup (`app/domain/email_policy.py`) | Rejects typos and throw-away addresses before a code is sent |
| hashlib.scrypt, secrets, hmac (standard library) | Password hashing, random tokens, constant-time compare (`app/domain/security.py`, `one_time_codes.py`) | No password library or sign-in provider to depend on |
| smtplib, Google Apps Script web app | Sending mail (sign-up code, password reset): the owner's Gmail through a small Apps Script over HTTPS; SMTP, Mailjet and Brevo as fallbacks (`app/providers/mail.py`) | Render's free plan blocks SMTP ports, so HTTPS to Apps Script is the free route |
| zipfile, json (standard library) | The account backup ZIP (`app/services/account_data.py`) | A plain ZIP with JSON and the original pictures can be opened without AdBanao |

### Why Pillow stays

Pillow checks every upload and draws every ad. A security scanner flagged a bug in its `ImageMath` feature, which
AdBanao never calls; no fixed release exists yet, so a dated exception is recorded in
[testing/security.md](testing/security.md) (expires 2027-03-31) and Pillow is upgraded as soon as a fix is released.
Older Pillow releases are affected as well and miss other fixes. pyvips, ImageMagick/Wand and OpenCV need system
libraries on the server, have their own advisories, and would need the ad renderer rewritten, which risks changing how
every ad looks. Libraries such as scikit-image and imageio read images but do not draw text.

## Frontend (React app in `web/`)

| Library | Purpose | Decision |
| --- | --- | --- |
| React 19, TypeScript 7 | All pages | Typed components |
| Vite 8 | Build and dev server | Fast, and a single-page app is enough here ([ADR 0005](adr/0005-vite-spa-frontend.md)) |
| Tailwind CSS 4 (+ `@tailwindcss/vite`) | Styles from the design tokens | One set of colours and sizes for both themes; only the create page has a style sheet of its own |
| TanStack Router | Routes, lazy page files, prefetch on hover, the page-change animation ([features/page-transitions.md](features/page-transitions.md)) | Type-safe routes; built-in view-transition hook |
| TanStack Query | Server data helpers | Caching and retries without hand-written code |
| React Hook Form + Zod | Forms and their checks | Same rules shown to the person and checked in code |
| openapi-fetch | Typed API calls, checked against the OpenAPI document | ApiError and the CSRF token are added in one place (`web/src/shared/api/client.ts`) |
| i18next, react-i18next | English and Bangla text (`web/src/shared/i18n/locales/`) | A test keeps the English and Bangla keys equal |
| lucide-react, clsx, class-variance-authority, tailwind-merge | Icons and class handling | Small, tree-shaken |
| Browser View Transition API | Slide and fade between pages | No library, no delay; skipped when "reduce motion" is set |
| ONNX Runtime Web with the u2netp model (served by the app, run in the browser) | Finds the product in a photo for "Remove background" | Runs on the person's own device, so photos are not sent to an AI service |
| Tesseract.js with English and Bangla (served by the app, run in the browser) | Reads the words of a finished ad back | Free, knows Bangla, and the picture stays on the person's device |
| DM Sans, Noto Sans Bengali (Fontsource packages) | Page fonts | Served by the app, so no other company sees the visitors |

## AI and image services (all free tiers)

| Service | Purpose | Fallback |
| --- | --- | --- |
| Google Gemini (`gemini-3.5-flash-lite`) | Ad words from the product facts; photo check when Cloudflare fails | Groq, OpenRouter, Cloudflare, then plain text |
| Groq (`openai/gpt-oss-120b`) | Ad words when Gemini fails | OpenRouter, Cloudflare, then plain text; the page says so |
| OpenRouter (`google/gemma-4-31b-it:free`) | Ad words when Gemini and Groq fail | Cloudflare, then plain text |
| Cloudflare Workers AI (Llama 3.3 70B, Llama 3.2 11B Vision) | Ad words when the others fail; photo check | Plain text; Gemini, then "not checked" |
| Cloudflare Workers AI (FLUX schnell) | Optional AI background pictures | Built-in backgrounds drawn by Pillow |

Model names are settings because providers retire models ([05-ai-engine.md](05-ai-engine.md)). The AI never invents
prices or claims: the words are checked against the product facts ([ADR 0003](adr/0003-three-state-results.md)).

## Data and hosting

| Tool | Purpose | Decision |
| --- | --- | --- |
| PostgreSQL 19 (local, CI) / Supabase (live, Singapore) | The database | Moved from Neon to Supabase in December 2026; free, no card. Row-level security is on for the new tables |
| SQLite | Quick local runs and tests | Same migrations run on both |
| Render (free, Docker, Singapore) | Runs the API and the React app from one image | One address, so the sign-in cookie needs no CORS ([ADR 0008](adr/0008-production-base-and-early-deployment.md)). The service sleeps when idle; a scheduled GitHub job (`keep-warm.yml`) pings `/health` and `/health/db` every 10 minutes |
| Sentry SDK (optional) | Error reports without personal data, only when `SENTRY_DSN` is set | Off by default; free plan ([ADR 0022](adr/0022-readiness-and-error-reports.md)) |
| Docker, Docker Compose | The image and the local database | Same image locally and online |
| GitHub Actions | All checks, the nightly security scan, the keep-warm ping | Free for a public repository |

## Testing and quality

| Tool | Purpose |
| --- | --- |
| pytest, pytest-cov, pytest-socket, polyfactory, time-machine, moto | Unit, integration and API tests; coverage; no real network in tests; factories; frozen clock; fake S3 |
| Schemathesis | Fuzzes the API against its OpenAPI document (74 operations) |
| Selenium 4, axe-core, Allure | Browser journeys on desktop and mobile, accessibility checks, screenshots |
| Vitest, Testing Library, jsdom | React component tests |
| Postman collection + Newman | API tests importable in Postman (219 assertions) |
| Ruff, mypy (strict), import-linter | Lint, format, types, layer rules |
| openapi-typescript | Generates the web app's API types from the OpenAPI document |
| ESLint (typescript-eslint, react-hooks, jsx-a11y, boundaries) | Strict lint and import rules for the new web code (ADR 0038) |
| Oxlint, Prettier, tsc | Web lint for every file, format, types (TypeScript 7; ESLint reads types with TypeScript 6) |
| Semgrep, pip-audit, npm audit, gitleaks, Trivy, Hadolint, OWASP ZAP | Code, dependency, secret, container and live-site scans; exceptions need a dated approval in `docs/testing/security.md` |
| mutmut | Weekly mutation test of `app/domain` |
| SonarCloud | Code quality and duplication gate on pull requests |

How the suites fit together and the latest recorded results: [08-testing.md](08-testing.md).

## Ways of working

Conventional Commits ending in a task id, short pull requests, one change at a time, merge only when CI is green,
manual deploy to Render, secrets only in the host's environment settings. See [09-contributing.md](09-contributing.md).
