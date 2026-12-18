# Testing: what exists and how to show it

The faculty asked (2026-12-04) to see, on request: unit testing, integration testing (optional), API testing, Selenium testing and Postman. This page says what each one is in this project, how to run it, where CI runs it, and what is missing. Last checked 2026-12-04 against CI run results (424 backend tests passed on PostgreSQL 16 (CI moved to 19 on 2026-12-04), 418 passed and 6 skipped on SQLite).

| Type | In this project | Count today | Run it | In CI | Missing |
| --- | --- | --- | --- | --- | --- |
| **Unit** | Pure logic with no database or network: price and fact checking, image checks, text normalising, admin rules, settings, storage backends, database URL | about 150 tests in `backend/tests/unit/` | `make test` or `python -m pytest backend/tests/unit` | `test (sqlite)`, `test (postgres)` | A coverage number is not measured |
| **Integration** (optional) | The real app with a real database: models, migrations up and down, ownership, sign-in, photo upload | about 110 tests in `backend/tests/integration/` | `python -m pytest backend/tests/integration` (set `TEST_DATABASE_URL` for PostgreSQL) | both test jobs, on SQLite and PostgreSQL 16 | Migration tests on the Neon database itself |
| **API** | Every route is called through FastAPI's test client with real requests: status codes, bodies, the standard error format, cookies, who may see what. Also `scripts/smoke_test.py` (25 checks) and `scripts/e2e_admin.py` (21 checks) call a running server over HTTP | most of the integration tests, plus 46 live-server checks | `python scripts/smoke_test.py http://localhost:8000` | `end-to-end` | A **Postman** collection (goal T2) and API checks against the **live** address (T4) |
| **Browser (end-to-end)** | **Selenium** drives a real Chrome on desktop and on a phone-sized screen: sign up with the emailed code, sign in, wrong password, make, check and edit an ad, a changed price caught, the admin console, Bangla, a script typed as a product name. A screenshot per step and an accessibility scan per page | 12 journeys in `tests/e2e/` | `make verify-e2e` | `end-to-end` (desktop and mobile) | The accessibility scan reports findings but does not block yet (P4) |
| **Start and stop scripts** | The scripts a developer runs, on PostgreSQL and SQLite | 12+ checks | `scripts/check_start_scripts.sh` | `start-script (postgres)`, `start-script (sqlite)` | Windows PowerShell never run |
| **Docker image** | Build the image, run it in production mode on PostgreSQL, check health, error format, non-root user, unsafe settings refused, a real photo upload | 8 steps | `docker build -f backend/Dockerfile .` | `docker-image` | The image on the live host after each deploy (T4) |
| **Quality gates** | Lint (ruff), types (mypy, reported only), pinned-package check | | `make lint` | `test (sqlite)`, `lock` | mypy has 7 known findings in the admin routes, not blocking yet |

## What to show if the faculty asks

1. **Unit and integration:** open the latest green run of `backend-ci` on GitHub (Actions tab), open `test (postgres)`, and show the line "424 passed". Locally: `make test`.
2. **API:** the same run, plus `python scripts/smoke_test.py https://adbanao.onrender.com` against the live site (not yet tried against the live address).
3. **Browser:** the `end-to-end` job log shows each Selenium journey as passed, and its `e2e-reports` download holds a screenshot per step. Locally: `make verify-e2e`.
4. **Postman:** `cd web && npm run test:api` with the API running (Newman, also part of `make verify-e2e`).

## Honest limits

- Nothing here has been run on Windows.
- The AI text providers were never called with a real key; tests use fakes.
- Photos are tested through the API only, not through a page (there is no upload page yet).
- Tests prove the code does what the tests say. They do not prove ads look good or that verification catches real mistakes; that needs the ad engine and verification goals (A and V) and a human reviewing sample ads.
