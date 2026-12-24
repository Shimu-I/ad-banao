# AdBanao test strategy and test-case catalogue

Owner: the team (humans). The agent implements these cases; it does not invent, weaken or delete them.

## 1. Principles
1. **Specification first.** Every test case is written here, with an ID, preconditions, steps and expected result, before code.
   The agent's job is to implement the case exactly and make it pass.
2. **Catalogue is the contract.** Changing a case's *Expected* column, deleting a case, or marking it `skip` needs a human
   approval in the PR (CODEOWNERS covers `docs/testing/**` and `backend/tests/**`, `tests/**`).
3. **Every bug becomes a regression case** (`REG-NNN` in regression.md) with a failing test first, then the fix.
4. **Scripted, not improvised.** One runner (`scripts/verify.py`, wrapped by `make verify*`) runs every suite the same way
   locally and in CI, writes machine reports, and prints a short summary. Nobody runs ad-hoc commands to "check".
5. **Zero flakes in mandatory suites.** A flaky test is fixed or quarantined within 24 h with a REG entry; quarantine never
   counts towards a gate.
6. **Evidence for evaluators.** Every CI run on `main` publishes an HTML evidence site (section 7).

## 2. Mandatory suites
| Suite | ID prefix | Tool | Runs against | When |
|---|---|---|---|---|
| Static and lint | LINT | ruff (format, lint, S), mypy strict, import-linter, tsc, ESLint, oxlint, check_todos | source | every change |
| Unit | UT | pytest, pytest-cov, hypothesis; Vitest | pure code, fakes | every change (affected), full before commit |
| Integration (optional suite, kept) | IT | pytest + PostgreSQL (Docker / CI service) | repositories, services, migrations | before commit, CI |
| API | API | pytest + httpx `TestClient`; Schemathesis (OpenAPI fuzzing) | running app (in-process and live URL) | before commit, CI |
| Selenium E2E | E2E | Selenium 4 + pytest + page objects, Chrome headless, screenshots | full stack (docker compose) | before PR, CI, post-deploy smoke |
| Postman | PM | Postman collection + Newman (cli, junit, htmlextra) | full stack, live (read-only folder) | before PR, CI, post-deploy |
| Security | SEC | security test cases (pytest/Selenium/Postman) + scanners (section 6) | source, image, running app | CI every PR; DAST nightly and before release |
| Regression | REG | any of the above | as recorded | always |

## 3. ID scheme and traceability
`<SUITE>-<AREA>-<NNN>`, e.g. `UT-NORM-004`, `API-AUTH-012`, `E2E-AD-003`, `PM-AUTH-002`, `SEC-AUTHZ-007`, `REG-001`.
Areas: AUTH, EMAIL, OAUTH, SESS, ADMIN, BRAND, PROD, IMG, AD, VER, APPR, GEN, GRD, NORM, RND, MOD, STOR, JOB, RATE, QUOTA, TEN, CSV, HDR.
- pytest: `@pytest.mark.tc("UT-NORM-004")` (one or more IDs per test).
- Vitest: test name starts with `[UT-WEB-003]`.
- Selenium: `@pytest.mark.tc("E2E-AD-003")`.
- Postman: request test names start with `[PM-AUTH-002]`.
`scripts/traceability.py` fails CI when: a catalogue case due in a completed phase has no test; a test has no ID; an ID is
unknown. It writes `reports/traceability.html` (case -> test -> last result), the matrix evaluators look at first.

## 4. Catalogue files
| File | Contents |
|---|---|
| lint-static.md | LINT cases (gates and their thresholds) |
| unit.md | UT cases for domain, services (with fakes), rendering, web units |
| integration.md | IT cases for repositories, migrations, transactions, jobs |
| api.md | API cases per endpoint: status codes, bodies, auth, errors |
| e2e-selenium.md | E2E user journeys with page objects and screenshots |
| postman.md | PM collection structure and cases |
| security.md | SEC cases and scanner gates |
| regression.md | REG cases from bugs |
| all-tests.md | Not a catalogue: every test file that exists, what it checks, how to run it by hand, and manual browser checks |
Columns: ID · Title · Phase (when the case becomes due) · Preconditions · Steps · Expected · Priority (P1 must, P2 should).

## 5. Running (agent and humans use the same commands)
To run one file, one test or one case by hand, and for what each test file checks, see [all-tests.md](all-tests.md).

| Command | Contents | Target time |
|---|---|---|
| `make verify-fast` | format check, lint, types, import contracts, unit tests affected by the diff (pytest-testmon, `vitest --changed`) | < 60 s |
| `make verify` | everything in fast + full unit + integration + API + Schemathesis + SAST + dependency audit + traceability | < 6 min |
| `make verify-e2e` | starts the stack (docker compose), Selenium suite headless, Newman collection | < 8 min |
| `make verify-security` | Semgrep, pip-audit, npm audit, osv-scanner, gitleaks, Trivy, ZAP baseline + API scan | < 10 min |
| `make evidence` | runs all suites and builds the evidence site in `reports/site/` | < 20 min |
| `make demo-tests` | evaluator mode: verbose pytest, Newman with colours, Selenium with a visible browser (slow-mo 300 ms) | live |
Every command writes `reports/summary.md` (under 40 lines: per-suite pass/fail/skip, duration, first 10 failures with test ID,
file:line and one-line reason) and full artifacts (JUnit XML, HTML, coverage, screenshots) under `reports/`.

## 6. Gates (CI blocks the merge)
| Gate | Threshold |
|---|---|
| Lint, format, types, import contracts | 0 errors |
| Unit + integration coverage | backend >= 85% branch, `app/domain` >= 95%; web >= 80% |
| Mutation score (weekly, `mutmut` on `app/domain`) | >= 80% killed; drops > 5 points open a task |
| API, Selenium, Postman | 100% of due P1 cases pass; P2 cases may be `xfail` only with a task id |
| Traceability | 100% of due cases implemented |
| SAST / dependencies / secrets / container | 0 high or critical; medium needs a dated, approved exception in `docs/testing/security.md` |
| DAST (ZAP baseline + API scan) | 0 high, 0 medium unaccepted |
| Performance smoke | API p95 < 800 ms on the CI stack for non-job routes |

## 7. Evidence for evaluators
- **Evidence site** (GitHub Pages, rebuilt on every push to `main`): index page with badges; Allure report combining unit,
  integration, API, Selenium and Postman results (JUnit imported) with history and Selenium screenshots per step;
  coverage HTML; traceability matrix; Newman htmlextra report; Schemathesis report; security scan reports (ZAP HTML,
  pip-audit, npm audit, Trivy, Semgrep SARIF summary); the exact commit and CI run link.
- **Live demonstration** (`make demo-tests`), in this order, about 6 minutes: unit tests verbose -> API tests ->
  Postman collection in the Postman app (or Newman) -> Selenium journey in a visible Chrome -> open the evidence site.
- **Postman workspace export**: `tests/postman/AdBanao.postman_collection.json` and environments importable by evaluators.

### 7.1 The 6-minute demo script (P0)
Before the session: `make setup` once, `cd web && npm ci && npm run build`. Start nothing else: `make demo-tests`
(Windows: `.venv/Scripts/python scripts/demo_tests.py`) starts a throw-away local API with fake AI if none is running,
and stops it at the end. No network is needed once it runs.

| Time | What runs | What to say and show |
|---|---|---|
| 0:00-1:00 | Banner 1/4, unit tests, `pytest -v` | Pure rules: price parsing, grounding (AI may not invent numbers), approval rules. One line per test. |
| 1:00-2:00 | Banner 2/4, API tests and coverage | Real HTTP calls in-process: approve is refused (409) until the latest check passed; download is refused until approved; an edit cancels approval. Coverage total at the end. |
| 2:00-2:45 | Banner 3/4, Newman | The same flow as a Postman collection: each request checks status, schema, time < 2 s and `X-Request-ID`. Offer to import `tests/postman/*.json` into Postman. |
| 2:45-5:00 | Banner 4/4, Selenium, visible Chrome, slow-mo 300 ms | Sign up, sign in/out, first ad with AI-labelled text, the check list, Approve, Download (the file's SHA-256 equals the server's), then an edit that cancels approval. |
| 5:00-6:00 | `reports/index.html` | Suites table with commit and date, pytest HTML, coverage, Newman report, one screenshot per Selenium step. |

Rehearsal checklist (P0-07), on the live site from a private window:
1. Wake the server 10 minutes before: open `https://adbanao.onrender.com/health` (about a minute the first time).
2. Sign up -> brand -> product -> Create my ad: the note says the words were written by AI (Gemini or Groq).
3. Edit a word -> the check list updates -> Approve -> Download a PNG.
4. `make demo-tests` green on the demo laptop; `reports/index.html` opens.
5. Fallback if AI quota is out: the ad still works with basic text, and the page says so ("AI did not answer, so this
   is plain text"). Say that every AI step has a non-AI fallback, then continue.
6. Live checks (need the smoke account in env vars, never in a file): `npm --prefix web run test:api:live -- --env-var
   smoke_email=... --env-var smoke_password=...`, `python scripts/ai_smoke.py https://adbanao.onrender.com <email>`,
   `python scripts/big_photo_check.py https://adbanao.onrender.com <email>` while watching Render's memory graph.

## 8. Test data and isolation
- Factories (polyfactory) for every model; no shared mutable fixtures. Time frozen with time-machine where time matters.
- AI, mail, DNS and OAuth providers are faked in unit/integration/API suites; Selenium and Postman run with
  `AI_FAKE=1`, `MAIL_SINK=file`, `DNS_FAKE=1`, `OAUTH_FAKE_IDP=1` (a local fake identity provider) so runs are deterministic.
- Each E2E/Postman run creates unique users (`e2e+<run>-<n>@adbanao.test` is allowed only when `APP_ENV=test`).
- Live post-deploy runs use a dedicated smoke account and read-only or self-cleaning requests.
