# Testing

What is tested, where the tests live, how to run them and which gates a change must pass.

The test cases themselves (IDs, steps, expected results) are written by the team in the test catalogue,
`docs/testing/` (start with `docs/testing/README.md`). The catalogue is the contract: code is done when its cases pass,
and only a person may change a case's expected result, delete a case or skip one. Every bug becomes a regression case
(`REG-NNN`) with a failing test first.

Every test file that exists, what it checks and how to run it by hand (plus checks to do by hand in a browser) is listed
in [testing/all-tests.md](testing/all-tests.md).

## Suites

| Suite | Tool | Where | Run with |
| --- | --- | --- | --- |
| Static (LINT) | Ruff, mypy strict, import-linter; tsc, ESLint, Oxlint, Prettier | `pyproject.toml`, `web/` | `make lint`; `cd web && npm run typecheck && npm run lint && npm run format:check` |
| Unit (UT) | pytest; Vitest + Testing Library | `backend/tests/unit/`; `web/src/**/*.test.ts(x)` | `make test`; `cd web && npm test` |
| Integration and API (IT, API) | pytest + FastAPI test client, SQLite and PostgreSQL | `backend/tests/integration/` | `make test`, `make test-pg` |
| Browser (E2E) | Selenium 4 + pytest, page objects, desktop and mobile profiles, axe-core, Allure | `tests/e2e/` | `make verify-e2e`, `make demo-tests` |
| Postman (PM) | Postman collection + Newman (cli, junit, htmlextra) | `tests/postman/` | `make verify-e2e`; `cd web && npm run test:api` (API on :8000) |
| Live scripts | Python scripts against a running stack | `scripts/smoke_test.py`, `e2e_admin.py`; `page_shots.py` (Selenium screenshot tool) | see `scripts/README.md` |
| Evaluation | 50 briefs through the ad steps: valid AI replies, facts read, time. Checks and repairs on those ads, and on ads with errors put in | `backend/tests/evaluation/`, `scripts/evaluate.py` | `make evaluate` (see [Evaluation](#evaluation)) |

## Case IDs in tests

Every test names the catalogue case it implements, so the traceability matrix can link case -> test -> result.
IDs look like `UT-NORM-004` or `REG-001`; one test may name several.

| Suite | How a test names its case | Example |
| --- | --- | --- |
| pytest (backend, Selenium) | `tc` marker on the test, its class or its module (`pytestmark`) | `@pytest.mark.tc("UT-NORM-004", "REG-004")` |
| Vitest | the test title (the `it`/`test` string, not the `describe`) starts with the IDs in brackets | `it("[UT-WEB-003] English and Bangla have the same keys", ...)` |
| Postman | every `pm.test` name starts with the IDs in brackets; the request name starts with the ID too | `pm.test("[PM-AUTH-002] status 200", ...)` |

Several IDs in brackets are separated by commas: `[UT-WEB-001, UT-WEB-002]`. A Postman request named `Setup: ...` only
prepares data for its folder and is not a test. A malformed `tc` marker (no ID, or not shaped like an ID) stops the run.

- Run one case: `pytest --tc UT-NORM-004` (repeat `--tc`, or separate IDs with commas).
- Check traceability: `make traceability` (`python scripts/traceability.py`). It fails when a case that is due has no
  test, a test has no ID, or an ID is not in the catalogue. A case is due when its phase is done in the task ledger (every
  row of the phase `done` or `skip`); a regression row once its status is `fixed`. `--phase P1` previews the gate as if
  every phase up to P1 were done. It writes `reports/traceability.html` (the matrix: case, tests, last JUnit result from
  `reports/`), `reports/traceability.json` and a `traceability:` line in `reports/summary.md`.
- Tests written before the catalogue are listed, per file, in `tests/traceability-baseline.txt`, each tagged with the task
  that clears it (P8-16). The gate fails on an entry whose file has no untagged test left, so the list only shrinks;
  a new test file must carry IDs from the start.

## Gates

| Gate | Threshold | Where |
| --- | --- | --- |
| Lint, format, docstrings (Ruff D, Google style), types, import contracts | 0 errors | `make verify-fast` (pre-commit hook), `make verify` (CI) |
| Every `TODO`/`FIXME` names a task, written `TODO(P2-11): reason` | 0 untagged | `scripts/check_todos.py` in `make verify-fast` (pre-commit) and `make verify` (CI) |
| Backend branch coverage | 85% total, 95% for `app/domain` | `make verify` (`scripts/check_coverage.py`), CI |
| Web coverage | 80% for `web/src/features` and `web/src/shared` | `make verify` (Vitest `--coverage`), CI |
| Lock files | `requirements*.txt` is the compiled form of its `.in` | `make lock-check`, CI `lock` job |
| Commit messages | Conventional Commits ending in a task id | commit-msg hook, `make commit-messages` (CI on pull requests) |
| Traceability | every due case has a test; every test has a known case ID | `make traceability`, `make verify` |
| Links in the docs | No broken links inside the repository | `make docs-links`, CI |

### The same commands locally, in the hook and in CI

The pre-commit hook runs `make verify-fast`, and every CI job installs its tools and then runs make targets only
(P1-09), so a green local run means the same commands pass in CI:

| CI job | Make target |
| --- | --- |
| `backend-ci` test (SQLite and PostgreSQL) | `make s3-test-server`, then `make verify` (`TEST_DATABASE_URL` picks the job's PostgreSQL; empty means SQLite) |
| `backend-ci` end-to-end | `make verify-e2e`: Newman, Selenium desktop and mobile, smoke test, demo users twice, admin checks |
| `backend-ci` docker-image | `make image-check`: the image with production settings against a throw-away PostgreSQL |
| `backend-ci` lock, start-script, web | `make lock-check`, `make start-scripts-check`, `make web-build` |
| `security` | `make verify-security ARGS="--skip zap"`; the ZAP job `make verify-security ARGS="--only zap"` |
| `commit-messages`, `docs` | `make commit-messages` (TITLE, RANGE), `make docs-links` |
| `evidence`, `mutation`, `page-shots` | `make evidence`, `make mutation`, `make page-shots` |

CI passes `PY=python` (no virtual environment there). `scripts/verify.py --only PREFIX` and `--skip PREFIX` choose
steps by name. The e2e stage writes the compose stack's logs to `reports/logs/compose.log` before it removes the stack.

## Fixtures and fakes

Shared by every backend test (`backend/tests/support/`, imported by `backend/tests/conftest.py`). Always on: `random`
and the factories are reseeded before each test (seed in the pytest header), and a test may open network connections
only to this machine (pytest-socket; mark it `@pytest.mark.enable_socket` if it really must go out).

| Fixture | What it gives |
| --- | --- |
| `db_session` | a SQLAlchemy session inside a transaction rolled back after the test, even when the code commits (PostgreSQL or SQLite) |
| `model_factories` | polyfactory factories for all 9 models, saving through `db_session`: `model_factories.AdFactory.create_sync()` builds the ad with its product, brand and owner |
| `app_client` | a TestClient of a fresh app whose requests use `db_session` (its lifespan is not started: on in-memory SQLite that would end the rollback transaction, REG-010) |
| `clock` | time frozen at 2026-01-01T00:00Z (time-machine); `clock.shift(timedelta(days=1))` |
| `scripted_ai` | `scripted_ai(reply, ProviderError("quota"))`: an AI provider answering from a script and recording prompts |
| `fake_dns` | a resolver with configured MX/A answers, NXDOMAIN and timeouts |
| `mail_sink` | `MAIL_SINK=file` in a temporary folder; with `APP_ENV=test` the app serves the newest message at `GET /test/mail/latest?to=` |
| `fake_idp` | a fake OpenID Connect provider (discovery, JWKS, authorize, token) served on 127.0.0.1; `python -m tests.support.fake_idp` runs it on its own |

`MAIL_SINK=file` (with `MAIL_SINK_DIR`) also works for a local stack; production refuses it, and the `/test/...` routes
exist only when `APP_ENV=test`.

## API suite

`backend/tests/api/` holds the catalogue's API cases (docs/testing/api.md), one file per area (`test_api_auth.py`,
`test_api_catalogue.py`, `test_api_ads.py`, `test_api_admin_health.py`), plus the regression cases they found.

- Fixtures (`backend/tests/api/conftest.py`): `anonymous`, `user_a` and `user_b` (a verified seller with a brand and a
  product with a photo; `.client`, `.user`, `.brand`, `.product`), `admin` (signed in on the admin page with the secret
  word), `new_client()` for more clients, `no_ai`. Requests go in-process through `db_session`, so nothing is kept.
- Every response is checked against the OpenAPI document: the status must be documented for the operation (errors are
  documented as `422` and `default`, body `ErrorBody` = `{error: {code, message, details, request_id}}`), and the body and media type must
  match it. A test fails on an undocumented status even when its own assertion would pass.
- `pytest backend/tests/api --base-url https://host` runs only the tests marked `readonly` against that server (with its
  own OpenAPI document); every other test is skipped there because it writes data.
- `test_api_fuzz.py` (API-FUZZ-001, marker `fuzz`): Schemathesis generates requests for every operation in-process, with a
  new admin-verified session and its CSRF token per example and email on (mail sink); checks `not_a_server_error`,
  `status_code_conformance`, `content_type_conformance` and `response_schema_conformance`. It is the `schemathesis` step
  of `make verify` and `make verify-security` (JUnit in `reports/junit/schemathesis.xml`); the other backend steps run
  with `-m "not fuzz"`. API-FUZZ-002 in the same file follows the OpenAPI links of a new brand and a new product to read
  and change it, and fails when no link was followed.

## One runner: make verify

Every check goes through `scripts/verify.py` (wrapped by make), so a local run and a CI run are the same commands.

| Command | Stage | What runs | Target time |
| --- | --- | --- | --- |
| `make verify-fast` | fast | Ruff format and lint, mypy, import contracts, `TODO` tags, tsc, ESLint, Oxlint; the backend tests the diff affects (pytest-testmon) and the changed web tests (`vitest --changed`) | < 60 s |
| `make verify` | full | the static steps, all backend tests with coverage and the coverage gates, all web tests with coverage, traceability, Schemathesis, Semgrep, pip-audit, npm audit and the exceptions table | < 6 min |
| `make verify-e2e` | e2e | Newman and Selenium (headless) (desktop, then the mobile profile): Newman against `--base-url` (:8000), Selenium against `--selenium-url` (:8001). Stacks that already answer are used; otherwise `docker compose -f compose.test.yml up` when Docker runs, else throw-away local APIs with fake AI; whatever was started is stopped | < 8 min |
| `make verify-security` | security | SEC-SCAN-001..010: Ruff `S`, Semgrep, pip-audit, osv-scanner, npm audit, gitleaks, Trivy, ZAP baseline and API scan, Schemathesis, Hadolint (needs `make security-tools` and Docker) | < 10 min |
| `make evidence` | evidence | full + e2e, then the evidence site in `reports/site/` (section [Evidence for evaluators](#evidence-for-evaluators)); `make evidence-site` rebuilds only the site from the reports on disk | < 20 min |
| `make demo-tests` | demo | evaluator mode, `scripts/demo_tests.py` (visible browser, slow-mo) | live |

The backend tests compare the API with `tests/contract/openapi.json` (LINT-API-014). After an intended API change, run
`make openapi`, then `cd web && npm run gen:api` (Linux with a Windows `node_modules`: `sh scripts/web_linux.sh gen:api`), and
commit both files with the change. `npm test` fails when `web/src/shared/api/schema.d.ts` is stale (LINT-API-015).

- Read `reports/summary.md` (under 40 lines): one row per step, then the first 10 failures as `ID | file:line | reason`,
  where ID is the failing test's case or the gate's LINT/SEC case. Full output per step is in `reports/logs/`, JUnit XML
  in `reports/junit/` (Newman's in `reports/newman/`). The exit code is 1 when any step failed.
- A step whose tool arrives with a later task is listed as *pending* until that task is `done` in the ledger; after that
  it runs, and a missing tool fails it. A tool asked for JUnit XML that writes none fails too.
- `make verify` runs the backend tests on PostgreSQL when Docker is running (`docker compose up db`, database
  `adbanao_test`), otherwise on SQLite with a warning line in the summary.
- Options go through `ARGS`: `make verify-e2e ARGS="--base-url http://localhost:8001"`; `ARGS="--list"` prints a stage's
  steps without running them. testmon keeps its data in `reports/.testmondata`; delete it to run every test again.

## Browser tests (Selenium)

- **Layout:** `tests/e2e/pages/` holds the page objects (one per page; tests never touch a selector), `support/stack.py`
  the API helpers that prepare data (accounts, a seller with a product and photo, the latest email code), `support/axe.py`
  the accessibility scan. One test file per catalogue area: `test_auth.py`, `test_ads.py`, `test_admin.py`,
  `test_i18n.py`, `test_security.py`, `test_smoke.py`.
- **Selectors and waits:** only `data-testid` attributes (`[data-testid="..."]`), only explicit waits (`WebDriverWait`);
  no `sleep`. A new control a journey needs gets a `data-testid` in the page.
- **Profiles:** `--device desktop` (default, 1366x900) or `--device mobile` (Chrome mobile emulation, 390x844, touch).
  Only tests marked `@pytest.mark.mobile` run in the mobile profile. Headless unless `--headed`; `--slowmo` slows each
  step for a demo.
- **Evidence:** every step saves `reports/e2e/<case>[-mobile]/NN-step.png`, a failure adds `failure.png`; both are
  attached to Allure (`--alluredir reports/allure-results`).
- **Accessibility:** axe-core (`web/node_modules/axe-core`, or `--axe-js`) runs once per page and writes `axe-NN-*.json`
  next to the screenshots and a summary in `reports/e2e/axe-summary.json`. `--a11y-gate`, which `make verify-e2e`
  uses, fails a test on a serious or critical finding (SEC-A11Y-001). `test_accessibility.py` visits every page in
  English and light and in Bangla and dark. A scan first waits for entrance animations to end.
- **Stacks:** `compose.test.yml` brings up PostgreSQL, the Newman API on :8000 (email off) and the Selenium API on :8001
  (which also answers PM-AUTH-004; `APP_ENV=test`, email written to a mail sink served by `GET /test/mail/latest`, the e2e admin from `ADMIN_EMAILS`).
  The API serves the built web app, so there is no separate web container. All AI is fake.
- **One case:** `pytest tests/e2e --tc AD-005 --base-url http://localhost:8001` (add `--device mobile --headed` to watch it).

## Postman collection

- **Layout:** `tests/postman/AdBanao.postman_collection.json` has the folders Auth, Catalogue, Ads, Security, Admin and
  Smoke. They run in order, and each creates its own user, so any folder runs alone (`--folder Ads`). A request whose name starts
  with `Setup:` only prepares data; every other request name and every `pm.test` name starts with its case ID.
- **Every request** is checked for `X-Request-ID` and a response under 2 s (60 s for Health, which may wake a sleeping
  server) by the collection's test script, and for its status and JSON schema by its own tests.
- **Schemas:** one `schema_<Type>` collection variable per response type (UserRead, AdRead, ErrorBody and so on), made from
  the API's OpenAPI by `python scripts/postman_schemas.py`. After changing a response model, run it again;
  `--check` reports drift without writing.
- **CSRF:** the collection keeps the newest `csrf_token` cookie and sends it as `X-CSRF-Token` on every POST, PATCH and
  DELETE; PM-SEC-004 removes it and expects 403.
- **Confirming an email:** PM-AUTH-004 runs at `mail_url` (:8001 in `local` and `ci`), the stack that keeps its emails for
  `GET /test/mail/latest`; every other request runs at `base_url`, where email is off. With only :8000 running, pass
  `--env-var mail_url=` to skip it.
- **Environments:** `local` (:8000, the e2e admin of the test stacks), `ci` (:8000, the seeded demo admin) and `live`
  (Smoke folder only; the smoke account is passed with `--env-var`, never saved). The Admin folder skips itself when the
  environment has no admin.
- **Commands:** `npm run test:api` (local), `npm run test:api:ci`, `npm run test:api:live` (from `web/`). Reports go to
  `reports/newman/` (JUnit XML and the htmlextra page). The CI `end-to-end` job runs the `ci` environment and keeps the
  reports.

## Security scans

- **One gate script:** every scanner except Ruff, npm audit and Schemathesis runs through `scripts/security_gate.py
  <scanner>`. The script writes the full report and its SARIF to `reports/security/`. It keeps only the findings the gate counts in
  `docs/testing/security.md`, drops those an unexpired accepted exception covers, and prints one `CASE | location | reason`
  line for each finding left.
- **Exceptions:** the "Accepted exceptions" table in `docs/testing/security.md` holds them, one dated row each, approved by the owner. An expired row,
  a row that no longer matches anything and a malformed row all fail the build. The table must be empty at release.
- **Tools:** Semgrep and pip-audit are in the dev lock. `make security-tools` downloads osv-scanner, gitleaks, Trivy and
  Hadolint at pinned versions with SHA-256 checks into `.tools/bin` (Linux x86_64 and macOS arm64; on Windows use WSL).
  Trivy builds and scans the image, and ZAP runs in its container against the stack, so both need Docker.
  Without buildx, Trivy's image is built from a staged copy of what `backend/Dockerfile.dockerignore` allows. The ZAP
  API scan signs in with a throw-away seller and leaves out sign-out and password change, which would end its session.
- **CI:** `.github/workflows/security.yml` runs the static scanners on every pull request and push and uploads their SARIF
  to code scanning. It runs ZAP against the `compose.test.yml` stack nightly, on demand, and on pull requests labelled `security`.
- **Pinning:** GitHub Actions are pinned to commit SHAs and the Dockerfile base images to digests; Renovate keeps them current.

## Latest recorded results

Recorded from the GitHub Actions run of pull request #193 on 2026-12-22 (all checks green; the same checks run on every
pull request, and the numbers are in each run's job summary).

| Suite | Result |
| --- | --- |
| Backend tests (pytest), SQLite | 1,290 passed, 10 skipped, 0 failed (197 s) |
| Backend tests (pytest), PostgreSQL 19 | 1,297 passed, 3 skipped, 0 failed (351 s) |
| Web tests (Vitest) | 133 passed, 0 failed |
| Schemathesis (API fuzzing against the OpenAPI document) | 74 operations, 0 failures |
| Postman collection (Newman) | 219 assertions, 0 failed |
| Selenium, desktop | 14 passed, 2 skipped, 0 failed |
| Selenium, mobile profile | 11 passed, 5 skipped, 0 failed |
| Smoke test, demo users, admin checks | passed |
| Static checks | Ruff format and check, mypy strict, import contracts, TODO tags, web typecheck, Oxlint, Prettier: 0 errors |
| Security | Semgrep, pip-audit, npm audit, exceptions table: passed; the nightly OWASP ZAP start-up failure was fixed on 2026-12-22 (next nightly run will confirm) |
| Traceability | passed (every due catalogue case has a test) |
| Page shots, docker image, start script | passed. (The React parity and visual-match checks, which compared the React pages pixel by pixel with the old copies, were retired on 2026-12-22 once every page was rewritten and accepted.) |

Skipped tests are the live-site cases (need a running public site) and mobile-only or desktop-only variants. A skip
never hides a failure: a skipped case needs a task id.

The catalogue in `docs/testing/` lists about 300 cases (unit 111, API 72, security 54, Postman 25, integration 24,
static 23). On 2026-12-17 the numbers were 746 backend tests, 76 web tests and 182 Newman assertions; the growth since
then comes from notifications, reports, backup/import/delete, password reset, the admin pages and the React pages.

Not recorded by a person's eyes yet: how the animated page changes, the notification overlay and the new Profile tiles
look in each browser. The animation is covered by a unit test of its direction rules only.

## Regression proofing (P1-19)

**Every bug gets a regression test before its fix.**
1. Add a row to [docs/testing/regression.md](testing/regression.md) (the team writes it; the agent proposes it):
   next free `REG-NNN`, date, the bug, the test and suite, the expected result after the fix, status `open`.
2. Write the test, tagged with the REG id and the original case: `@pytest.mark.tc("REG-005", "API-QUOTA-001")`
   (Vitest/Postman: `[REG-005]` in the title). Run it and see it fail for the reason the row gives.
3. If the fix is not part of the current task, mark the test
   `@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P3-09")` with the task that fixes it. The
   suite stays green; when the fix lands the test passes, strict turns that into an error, and the fixer removes
   the mark. `raises` keeps a broken test from passing as the expected failure.
4. Fix, remove the mark, set the row to `fixed`. Rows are never deleted.

REG-001..007: REG-001 (UT-GEN-014) and REG-002 (API-APPR-001/002, SEC-AUTHZ-004) are fixed and tagged; REG-003 is
`backend/tests/integration/test_regressions.py` (16 MP photo, 5 edits, RSS growth < 150 MB; Linux and Windows);
REG-004 is a Selenium journey (`tests/e2e/test_regressions.py`), fixed in P5-12; REG-005,
REG-006 and REG-007 in `test_regressions.py` are fixed.

**Flaky tests (LINT-ALL-022).** Every pytest step of `scripts/verify.py` records its failures
(`--failed-ids-out`, plugin `tests.support.rerun`, loaded from pytest.ini). When the step fails, its failed tests (at
most 20) run once more with `--only-ids`, without coverage, testmon or Allure output. A test that passes then is
listed in `reports/summary.md` as `flaky: failed, then passed on rerun`, and the step still fails: fix it, or
quarantine it with a REG row and a strict xfail naming the task, within 24 hours. Locally and in CI alike.

**Golden images (UT-RND-004).** `backend/tests/unit/test_golden_images.py` draws one fixed scene in every size x
template and compares it with `backend/tests/goldens/render/` (mean absolute difference < 1.5 of 255). A new or
changed picture fails and leaves a candidate and a diff in `reports/goldens/`. Approval step: `make goldens-review`
(side-by-side page `reports/goldens/review.html`), then `make goldens-approve REASON="..."`, which copies the
candidates and adds a row (date, approver, pictures, scores, reason) to `backend/tests/goldens/APPROVALS.md`. Never
copy a golden by hand. `test_designed_ads.py` does the same for the 8 arrangements of the playbook in every size.

**Version numbers.** Ad versions and check runs keep `RENDERER_VERSION` and `RULESET_VERSION`.
`backend/tests/unit/test_version_numbers.py` fails when the golden pictures, the layout tables or the decisions of the
checks change and the number does not: raise it and add the line the test prints to
`backend/tests/goldens/versions.json`. Lines of earlier versions stay as they are.

**Mutation testing (LINT-ALL-023).** `make mutation` runs mutmut on `backend/app/domain` (settings in
`backend/setup.cfg`, run from backend/ so mutants are named `app.domain.*` as the tests import them; tooling tests are left out) and fails when fewer than 80% of mutants are
killed; results in `reports/mutation/` (`summary.json`, `survivors.txt`; `mutmut show <name>` for one).
`.github/workflows/mutation.yml` runs it weekly. mutmut needs fork(): Linux, WSL or CI.

## Evaluation

`scripts/evaluate.py` sends the 50 briefs of `backend/tests/evaluation/briefs.jsonl` through the app's own code: the plain rules and an AI read the
seller's words, an AI writes the texts, an AI plans three variants, and all three are drawn in their arrangements. Then the rules check
the three ads and the app repairs what they find, first as the ads are, then with ten kinds of errors put in (`scripts/evaluation_checks.py`).

| Command | What it does |
| --- | --- |
| `make evaluate` | a stand-in AI, no network, about two minutes, with `ARGS="--jobs 4"` under one; shows that every step runs. `make verify` runs it as a test |
| `make evaluate ARGS=--real` | the AI services with a key in `.env`, by hand; 5 seconds between briefs. `--limit 5` takes only the first five, `--ask plan` only that AI step |
| `make evaluate ARGS="--plans FILE --jobs 4"` | the plans in the `results.json` of an earlier run (under `reports/evaluation/`) again, without asking an AI: for a change of the renderer or the rules |
| `... --raters 8` | also pictures and sheets for 8 people, in `reports/evaluation/rating/` |

It writes `reports/evaluation/summary.md` and `results.json`. How to read them:

- An AI step ends as `first` (the first reply was valid), `repaired` (the second reply of the same service), `later` (more replies, or another service after
  a bad reply), `basic` (no valid reply: the app's own text or rules) or `no_reply`. Valid means `first` or `repaired`, counted over the briefs that got a reply.
- Every brief starts with all services in good health. In the app, a service with two bad replies in a row is left out for the rest of the day.
- The targets are those of the exit gate of P5: 95% valid, and 95 of 100 ads in less than 20 seconds. The stand-in never meets a target ("cannot say").
- `results.json` has every plan as a whole and the reasons why replies were sent back.
- "Blocking rate" is the share of ads that cannot be approved as they were made. An error that no rule finds ends the run with exit code 1.
- A problem counts as repaired when it is gone after the app's own repair. One error can be several problems (a lower price also makes the discount wrong).
- `--jobs` works on several briefs at once, so the drawing times of such a run are a little too long.
- A real run uses 3 to 8 calls per brief of the free daily quota, up to 6 more for each further service it has to try. The run keeps the daily budgets of the
  settings, but it does not know the calls the app made that day, and the app does not see those of the run.

### Results of the checks (P6-10, 2027-01-02)

The plans that Gemini and Groq made on 2026-12-31 (4 of the 50 came from the rules), drawn and checked with `RULESET_VERSION` 9 and the two repairs added on 2027-01-02 (new photo, new drawing):

| | |
| --- | --- |
| ads as they were made | 150; none is stopped (blocking rate 0%); 7 get advice, 5 of them for too many words |
| ads with an error put in | 461; the right rule found every one, and none of them can be approved |
| errors with a repair (price, brand, claim, number, phone number, contrast, discount, new product photo, picture of another product) | 411 ads with 544 problems: all repaired, all can be approved afterwards |
| error without a repair (offer over) | 50 ads with 50 problems: none repaired; only the seller knows whether the offer goes on |
| exit gate of P6, at least 80% of the blocking problems repaired | **met: 91.6% over all kinds** (75% before the two repairs), 100% over the kinds that have a repair |

The total depends on how often each kind is put in (here each once per brief where it fits), not on how often sellers make it. The errors are clear ones, chosen
by the agent; subtle ones, such as numbers written as words, are not in the set.

### Rating by people

`--raters 8` writes `pictures/ad-01.png` and so on, one ad per brief, a sheet for each person (`rater-01.csv`, each in another order) and `key.csv`, which says who planned
which ad and is **not given to the raters**. Each person gets the pictures and one sheet, looks at the ads alone, and gives 1 to 5 points (5 is best) for focus,
tidiness, tone and buyers, says whether they would post it, and may add a note. No ratings exist yet: the pictures were made again with the shapes of P6-11 on 2027-01-02 (same results of the checks), and people rate them in P8-15.

## Evidence for evaluators

### Evidence site (P1-18)
`make evidence-tools` once (installs Allure 3 from `tools/allure/`, pinned with a lockfile), then `make verify-security`
(optional, fills the security rows) and `make evidence`. Open `reports/site/index.html` from disk: it needs no server
and no network. `scripts/evidence_site.py` builds it from what is in `reports/`:

| Page | What it shows |
| --- | --- |
| `index.html` | commit (and whether the tree had uncommitted changes), build time, badges (tests, backend and web coverage, traceability, security; also saved as `badges/*.svg`), one row per suite with its result and run time |
| `allure/index.html` | one Allure report of the backend, web, Schemathesis and Newman JUnit results and the Selenium Allure results (screenshot per step, axe results); history over the last 20 builds in `reports/allure-history.jsonl` |
| `coverage/`, `web-coverage/` | coverage.py (branch) and Vitest HTML |
| `traceability.html` | catalogue case -> tests -> last result |
| `newman/index.html` | the Newman htmlextra report, offline copy: its CDN styles and scripts are removed, so every section is expanded |
| `schemathesis.html` | API-FUZZ-001 cases and the run's output |
| `security.html` + `security/` | per scanner: gate result after the exceptions table, raw findings by level or risk, SARIF/JSON/ZAP HTML |
| `screenshots.html` | every Selenium step's screenshot |

A report that is missing shows as "not run", never as passed. The build fails when Allure is missing or when any page
would load a script, style or image from another host or carries an analytics tag (LINT-ALL-021); Allure runs with
its `allure2` plugin and `ALLURE_NO_ANALYTICS=true`, because its other plugins embed Google Analytics. CI:
`.github/workflows/evidence.yml` builds the site on `main` and keeps it as an artifact; GitHub Pages is P8-10.

### SonarQube (local)
A local SonarQube Community server (Docker image, LGPL, never shipped) gives a second view of bugs, smells, duplication
and coverage. Once: Docker running; on Linux `sudo sysctl -w vm.max_map_count=524288`; `make sonar-up`, then
`make sonar-token` (writes the admin password and SONAR_TOKEN to `.env` only). Each scan: `make sonar` measures backend
(`coverage.xml`) and web (`lcov.info`) coverage, scans, and writes `reports/sonar/summary.json`, which the SonarQube section
of `reports/index.html` reads. Dashboard: http://localhost:9000/dashboard?id=adbanao. Web coverage there is measured on all
of `src/` for the dashboard; the 80% gate still covers `features/` and `shared/`.

### Live demo
`make demo-tests` (Windows: `.venv\Scripts\python scripts\demo_tests.py`) runs the unit tests, the API tests with
coverage, Newman and Selenium (visible browser), then writes `reports/index.html` with the pytest HTML report,
coverage, the Newman report and a screenshot per Selenium step. What to show is in [Test types at a glance](#test-types-at-a-glance)
below; the faculty-review version of that page is [31-testing.md](archive/31-testing.md) and the earlier strategy is in
[10-testing-strategy.md](archive/10-testing-strategy.md).

## Test types at a glance

The faculty asked (2026-12-04) to see, on request, unit, integration (optional), API, Selenium and Postman tests. Each
one, where it lives and how to show it (counts change; `reports/summary.md` after `make verify` has today's numbers):

| Type | What it covers here | Where | Run it |
| --- | --- | --- | --- |
| Unit | Pure logic with no database or network: prices and facts, image checks, normalising, moderation, rendering, settings | `backend/tests/unit/` | `make verify-fast`, or `pytest --tc UT-NORM-004` for one case |
| Integration | The app with a real database: models, migrations up and down, ownership, sign-in, uploads, storage | `backend/tests/integration/` | `make verify` (PostgreSQL in CI and on the compose stack) |
| API | Every route through FastAPI's test client, schema fuzzing with Schemathesis, the security cases | `backend/tests/api/` | `make verify` |
| Postman | The API collection run by Newman against a running stack | `web/postman/` | `make verify-e2e` (or `cd web && npm run test:api`) |
| Browser (Selenium) | Real Chrome on desktop and phone sizes, a screenshot per step and an accessibility scan per page | `tests/e2e/` | `make verify-e2e` |
| Security | Semgrep, pip-audit, npm audit, gitleaks, Trivy, ZAP | see [Security scans](#security-scans) | `make verify-security` |

To show it: open the latest green `backend-ci` run on GitHub, or run `make demo-tests` locally and open
`reports/index.html`. Honest limits that still hold: nothing is run on Windows in CI, and tests prove the code does
what the cases say; whether ads look good still needs a person reviewing sample ads (the golden pictures help, see
[Regression proofing](#regression-proofing-p1-19)).

