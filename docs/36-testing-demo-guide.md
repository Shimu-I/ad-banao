# Testing and demo guide: how to run every test, locally and on GitHub

For the current list of every test, what it checks and how to run it by hand, see
[testing/all-tests.md](testing/all-tests.md); this guide was written for 17 Dec 2026 and some of it is older.

Written for Project Update 2 (17 Dec 2026). Every command is run from the repository root with the virtual environment active (`source .venv/bin/activate`) unless it says otherwise. Start with `git checkout step-01-repo-setup && git pull`.

| Kind | Tool | Files |
|---|---|---|
| Unit and API tests, backend | pytest | `backend/tests/` |
| Unit tests, frontend | vitest | `web/src/**/*.test.ts(x)` |
| End-to-end browser tests | Playwright and Selenium | `scripts/e2e_*.py`, `scripts/selenium_auth.py` |
| API tests with positive and negative cases | Postman collection, run by Newman | `docs/postman/AdBanao.postman_collection.json` |
| Code quality | SonarQube Cloud | sonarcloud.io, organisation `shimu-i` |

## 1. Run everything on GitHub (nothing to install)

Every pull request and every merge runs the checks in `.github/workflows/backend-ci.yml`.

1. Open the repository on GitHub, then **Actions**, then the newest run of the workflow on `step-01-repo-setup`.
2. Open a job to see its log:
   - `test (sqlite)` and `test (postgres)`: the backend pytest suite on both databases.
   - `web`: frontend lint, type check, vitest tests and the production build.
   - `end-to-end`: starts the real API on PostgreSQL, then runs the API smoke test, demo-user seeding, the Playwright tests (sign up, sign in, profile, admin, and the core feature: make an ad, edit it, download it), the **Selenium** test and the **Postman collection through Newman**. Look for lines starting with `PASS`.
   - `start-script`, `docker-image`, `lock`, `page-shots`, `visual-match`: start scripts, the Docker build, the dependency lock check, page screenshots and the home-page pixel match.
3. Render deploys a merge only after all checks are green.

## 2. Run the tests on your own computer

### 2.1 Unit tests (backend)

```
python -m pytest backend/tests/unit -q
python -m pytest backend/tests/unit/test_moderation.py -v
python -m pytest -q
python -m pytest --cov=backend/app --cov-report=term-missing -q
```

- The first line runs only the unit tests (346 passed, 4 skipped on 17 Dec).
- The second shows one file in detail (the bad-word filter, 9 tests).
- The third runs everything (531 passed, 10 skipped). Skipped tests need PostgreSQL, S3 or similar and run in CI.
- The fourth adds the coverage report (92% on 17 Dec). If `--cov` is not recognised, run `pip install pytest-cov` first.

### 2.2 Unit tests (frontend)

```
cd web
npm ci
npm test
cd ..
```

65 tests in 12 files passed on 17 Dec. A "Node 22 vs 24" warning is harmless. If `vitest: not found` appears, `npm ci` was not run.

### 2.3 Start the app (needed for the browser tests and Postman)

Use SQLite so no PostgreSQL is needed. In **terminal 1**:

```
cd backend
DATABASE_URL=sqlite:///./e2e.db python -m uvicorn app.main:app --port 8000
```

Leave it running. If you see "connection refused ... port 5432", the app tried PostgreSQL: set `DATABASE_URL` as above. (`./start-adbanao.sh` also starts everything, with PostgreSQL in Docker.)

Note: this serves the old plain pages. The Create page test needs the built React app (section 2.5).

### 2.4 Browser tests, Playwright and Selenium

In **terminal 2**, run each command on its own line:

```
pip install playwright selenium
playwright install chromium
python scripts/e2e_auth.py http://localhost:8000
python scripts/selenium_auth.py http://localhost:8000 --show
```

- `e2e_auth.py` (Playwright): bad email explained, sign up, duplicate email refused, wrong and right password, profile saved, sign out.
- `selenium_auth.py` (Selenium): bad email explained, sign up, wrong password refused, sign in, the server knows the session, sign out. `--show` opens a visible Chrome window. It needs Chrome installed.
- Admin console: `python scripts/e2e_admin.py http://localhost:8000` and `python scripts/e2e_admin_page.py` (needs `ADMIN_EMAILS` set as in the CI file).

### 2.5 Browser test of the core feature (make an ad, edit, download)

```
cd web && npm ci && npm run build && cd ..
cd backend
WEB_DIR=../web/dist DATABASE_URL=sqlite:///./e2e.db python -m uvicorn app.main:app --port 8001
```

Then, in another terminal: `python scripts/e2e_ad.py http://localhost:8001`. It signs up, makes a brand, product, photo and ad through the API, opens the Create page, double-clicks the headline and types a new one, checks the server saved it, clicks Download PNG and checks the picture is 1200 x 630. If it is awkward on your computer, show the `end-to-end` job on GitHub instead; it runs the same script.

### 2.6 API tests, Postman

The collection has 25 requests with positive and negative cases and assertions on status codes and response bodies (health, sign up, duplicate email, bad email, short password, profile, brands, products and price parsing, sign out, signed-out access, wrong password, sign in).

- **In Postman:** Import `docs/postman/AdBanao.postman_collection.json`, open it, press **Run**. The variable `baseUrl` is `http://localhost:8000`; change it to `https://adbanao.onrender.com` to test the live site (the first request may take a minute while the free server wakes).
- **In a terminal (Newman):** `npx newman run docs/postman/AdBanao.postman_collection.json --env-var baseUrl=http://localhost:8000`

### 2.7 Smoke test

`python scripts/smoke_test.py http://localhost:8000` (or the live address). It checks the API end to end and that a second user cannot see the first user's data.

## 3. SonarQube Cloud

Analysis runs automatically on the repository. Open sonarcloud.io, organisation `shimu-i`, project `ad-banao`, and show bugs, vulnerabilities, code smells, duplication and the Quality Gate. Coverage shows no data because coverage is not sent from CI yet, so the Quality Gate may be red; say so plainly. To fix: add `pytest-cov` to the locked requirements, write `coverage.xml` in CI, and add a `SONAR_TOKEN` secret and a scan step.

## 4. Demo order (about 8 minutes of testing talk)

1. Unit tests: section 2.1 lines 2 to 4, then 2.2.
2. Browser tests: show the Selenium window (2.4), or the `end-to-end` job on GitHub.
3. Postman: Run the collection in Postman and point at the green assertions.
4. SonarQube dashboard.
5. If anything fails on screen, say "let me show the same tests passing in CI" and open the Actions run.

## 5. Honest wording

- Say 92% coverage, not "fully tested". Coverage is measured locally, not yet in CI.
- Postman, Selenium and Playwright are run in CI on every change.
- Not done: a smoke test against the live site after each deploy; coverage in SonarQube; the verification results screen.
