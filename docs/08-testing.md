# Testing

What is tested, where the tests live, how to run them and which gates a change must pass.

The test cases themselves (IDs, steps, expected results) are written by the team in the test catalogue,
`docs/testing/` (start with `docs/testing/README.md`). The catalogue is the contract: code is done when its cases pass,
and only a person may change a case's expected result, delete a case or skip one. Every bug becomes a regression case
(`REG-NNN`) with a failing test first.

## Suites

| Suite | Tool | Where | Run with |
| --- | --- | --- | --- |
| Static (LINT) | Ruff, mypy strict, import-linter; tsc, Oxlint | `pyproject.toml`, `web/` | `make lint`; `cd web && npm run typecheck && npm run lint` |
| Unit (UT) | pytest; Vitest + Testing Library | `backend/tests/unit/`; `web/src/**/*.test.ts(x)` | `make test`; `cd web && npm test` |
| Integration and API (IT, API) | pytest + FastAPI test client, SQLite and PostgreSQL | `backend/tests/integration/` | `make test`, `make test-pg` |
| Browser (E2E) | Selenium 4 + pytest, page objects, screenshots | `tests/e2e/` | `make demo-tests` |
| Postman (PM) | Postman collection + Newman (cli, junit, htmlextra) | `tests/postman/` | `cd web && npm run test:api` (API running) |
| Live scripts | Python scripts against a running stack | `scripts/smoke_test.py`, `e2e_auth.py`, `e2e_admin.py`, `e2e_admin_page.py` | see `scripts/README.md` |
| Evaluation | Ads with injected errors | `backend/tests/evaluation/` | planned |

Tests are tagged with their catalogue IDs (`@pytest.mark.tc("UT-NORM-004")`). Running one case by ID
(`pytest --tc UT-NORM-004`) and the traceability report arrive with task P1-11.

## Gates

| Gate | Threshold | Where |
| --- | --- | --- |
| Lint, format, docstrings (Ruff D, Google style), types, import contracts | 0 errors | `make lint`, CI |
| Every `TODO`/`FIXME` names a task, written `TODO(P2-11): reason` | 0 untagged | `scripts/check_todos.py` in `make lint`, pre-commit, CI |
| Backend branch coverage | 85% total, 95% for `app/domain` | `make coverage` (`scripts/check_coverage.py`), CI |
| Web coverage | 80% for `web/src/features` and `web/src/shared` | `npm run test:coverage`, CI |
| Lock files | `requirements*.txt` is the compiled form of its `.in` | CI `lock` job |
| Commit messages | Conventional Commits ending in a task id | commit-msg hook, CI on pull requests |
| Links in the docs | No broken links inside the repository | `make docs-links`, CI |

The single runner (`make verify-fast`, `make verify`, `make verify-e2e`, `make verify-security`, writing
`reports/summary.md`) arrives with task P1-12; until then use the commands above.

## Today

On 2026-12-16: backend 592 passed and 10 skipped on SQLite (91% branch coverage, 97% for `app/domain`); web 74 tests
in 12 files. Integration tests also run on PostgreSQL 19 in CI.

## Evidence for evaluators

`make demo-tests` (Windows: `.venv\Scripts\python scripts\demo_tests.py`) runs the unit tests, the API tests with
coverage, Newman and Selenium (visible browser), then writes `reports/index.html` with the pytest HTML report,
coverage, the Newman report and a screenshot per Selenium step. What to show and the honest limits are in
[31-testing.md](31-testing.md); the earlier strategy is in [10-testing-strategy.md](archive/10-testing-strategy.md).
