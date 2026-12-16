# Technology stack

What AdBanao is built with, why, and the exact version in use. Checked on 2026-12-04. Versions marked "locked" are pinned in a lock file (`backend/requirements.txt`, `web/package-lock.json`); the rest is the version CI or Docker runs.

## Decided 2026-12-04 (owner: "latest, not a beginner framework")

React with Vite was chosen over Next.js. Reason: the app sits behind sign-in, so it does not need server-side rendering, and Vite builds plain files that the one Docker image serves at the same address as the API (no second service, no cross-site cookie problem). Next.js 16 would need a second Node service on Render and a proxy between the two.

## Frontend (`web/`)

| Part | Technology | Version | What it does here |
| --- | --- | --- | --- |
| UI library | React | 19.3.1 (locked) | Components and state |
| Language | TypeScript | 7.0.2 (locked, native compiler) | Type checking (`npm run typecheck`) |
| Build and dev server | Vite | 8.4.1 (locked) | `npm run dev`, `npm run build`; dev server proxies `/api` to the API |
| Styling | Tailwind CSS | 4.3.5 (locked) | Utility classes, design colours as tokens |
| Components | shadcn/ui pattern (class-variance-authority, tailwind-merge, clsx), lucide-react icons | locked | Button, Card (more to come) |
| Routing | TanStack Router | 1.170.46 (locked) | Typed routes, base path `/next` |
| Server data | TanStack Query | 5.108.4 (locked) | Caching API calls (used from the sign-in step on) |
| Forms | React Hook Form + Zod | 7.92.0, 4.6.7 (locked) | Forms and validation (used from the sign-in step on) |
| Languages | i18next + react-i18next | 27.2.10, 18.0.3 (locked) | English and Bangla, same copy and storage key as the old pages |
| Tests | Vitest, Testing Library, jsdom | 5.1.2 (locked) | 16 tests today |
| Lint | Oxlint | 1.96.0 (locked) | `npm run lint` |
| Node (build only) | Node.js | 26 (LTS) | CI and the Docker build stage |

## Backend (`backend/`)

| Part | Technology | Version | What it does here |
| --- | --- | --- | --- |
| Language | Python | 3.12 now (3.15 is out; upgrade is the next step) | |
| Web framework | FastAPI | 0.165.0 (locked) | The API |
| Data models | Pydantic | 2.14.4 (locked) | Validation, settings |
| Database access | SQLAlchemy | 2.1.9 (locked) | Tables and queries |
| Migrations | Alembic | 1.20.1 (locked) | `alembic upgrade head` |
| Database driver | psycopg | 3.3.9 (locked) | PostgreSQL |
| Images | Pillow | 13.0.0 (locked) | Photo checks, later the ad renderer |
| Passwords | scrypt (standard library) | | Password hashing |
| Tests | pytest, httpx | 9.2.0 (locked) | 424 tests |
| Quality | Ruff, mypy | locked | Lint, types |

## Data and hosting

| Part | Technology | Version | Notes |
| --- | --- | --- | --- |
| Database | PostgreSQL | 19 in CI and Docker Compose; the live Neon database is still 18 | 19 was released 2026-11-19; Neon supports it for new projects |
| Database host | Neon (free) | Singapore | Sleeps after 5 minutes idle |
| App host | Render (free), Docker | Singapore | One image: API plus the pages plus the React app. Sleeps after 15 minutes idle |
| Photos | In the database (`stored_files`) | | Bucket later (R2 needs a card) |
| CI and deploy | GitHub Actions, Render auto-deploy after CI passes | | |

## Testing tools

| Kind | Tool today | Asked by the faculty |
| --- | --- | --- |
| Unit | pytest, Vitest | yes |
| Integration | pytest with a real database (SQLite and PostgreSQL) | yes (optional) |
| API | pytest with FastAPI's test client, live-server scripts | yes; Postman collection planned (T2) |
| Browser | Playwright (Python) | Selenium planned (T3) |

## Open items

- Python 3.15: try it in CI; fall back to 3.14 if a package has no wheel yet.
- Neon: move the live database to PostgreSQL 19 (new project; the live data is test data only).
- TypeScript 7 is new: the editor and some lint plugins lag. Type checking uses TypeScript 7; if a tool needs the old API, TypeScript 6 is kept beside it.
