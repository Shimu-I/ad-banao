# LINT: static analysis and lint gates

| ID | Title | Phase | Steps | Expected | Pri |
|---|---|---|---|---|---|
| LINT-PY-001 | Formatting | P1 | `ruff format --check backend scripts` | exit 0, "0 files would be reformatted" | P1 |
| LINT-PY-002 | Lint rule sets | P1 | `ruff check backend scripts` with E,F,W,I,UP,B,SIM,RUF,S,N,PL,ANN,ASYNC,PT,DTZ,TRY,ERA,D | exit 0; ignore list contains only task-tagged entries | P1 |
| LINT-PY-003 | Strict typing | P1 | `mypy` (strict, pydantic plugin) on backend/app | exit 0; no `# type: ignore` without an error code and reason | P1 |
| LINT-PY-004 | Layer contracts | P1 | `lint-imports` | all contracts kept; domain imports no sqlalchemy/fastapi/httpx/app.db/app.api/app.providers | P1 |
| LINT-PY-005 | No bare broad except | P1 | `rg -n "except Exception:\s*$\|except:\s*$" backend/app` piped to checker; Ruff BLE001 | 0 matches outside an allow-list with task ids | P1 |
| LINT-PY-006 | Docstrings | P1 | Ruff D (google) on app/ | every public module/class/function documented | P1 |
| LINT-ALL-007 | TODO hygiene | P1 | `python scripts/check_todos.py` | every TODO/FIXME has `(<task-id>)` that exists in TASKS.md | P1 |
| LINT-WEB-008 | Type check | P1 | `npm run typecheck` | 0 errors; `rg "@ts-nocheck\|@ts-ignore" web/src` returns 0 after P4-12 | P1 |
| LINT-WEB-009 | Lint | P1 | `npm run lint` (ESLint strict-type-checked, jsx-a11y, boundaries; oxlint) | 0 errors, 0 warnings | P1 |
| LINT-WEB-010 | Format | P1 | `npx prettier --check src` | exit 0 | P1 |
| LINT-WEB-011 | No unsafe DOM | P4 | ESLint `no-restricted-properties` for innerHTML/outerHTML/insertAdjacentHTML, React `dangerouslySetInnerHTML` | 0 uses | P1 |
| LINT-DB-012 | Migration round trip | P1 | on PostgreSQL: `alembic upgrade head && alembic downgrade -1 && alembic upgrade head` | all succeed | P1 |
| LINT-DB-013 | Model/schema drift | P1 | `alembic check` (autogenerate diff) | "No new upgrade operations detected" | P1 |
| LINT-API-014 | OpenAPI snapshot | P2 | export OpenAPI JSON; compare to `tests/contract/openapi.json` | identical, or PR updates snapshot with reviewer approval | P1 |
| LINT-API-015 | Generated client fresh | P4 | `npm run gen:api && git diff --exit-code src/shared/api/schema.d.ts` | no diff | P1 |
| LINT-DOC-016 | Docs links | P1 | lychee on docs/ and README | 0 broken links | P2 |
| LINT-DEP-017 | Licences | P1 | `pip-licenses` and `license-checker` against an allow-list (MIT, BSD, Apache-2.0, ISC, MPL-2.0, PSF, Unlicense, CC0, OFL for fonts) | 0 disallowed (GPL/AGPL/non-commercial) | P1 |
| LINT-ALL-018 | Traceability | P1 | `python scripts/traceability.py` | exit 0 when every due case has a test, every test has an ID and every ID is in the catalogue; otherwise exit 1 naming each case/test; writes reports/traceability.html and a line in reports/summary.md | P1 |
| LINT-ALL-019 | Verify runner | P1 | `python scripts/verify.py fast` (and full, e2e, security, evidence, demo) | runs the steps of docs/testing/README.md section 5; writes JUnit XML per step under reports/junit/; reports/summary.md <= 40 lines with per-step result and first 10 failures as ID / file:line / reason; exit code 1 when any step fails | P1 |
| LINT-ALL-020 | Evidence site | P1 | `make evidence`, or `python scripts/evidence_site.py` on existing reports | writes reports/site/index.html with commit, date and badges (tests, backend and web coverage, traceability, security); links Allure (unit, API, Schemathesis, Selenium and Newman results in one report), coverage, traceability, Newman htmlextra, Schemathesis and security reports; a missing input is shown as "not run", never as passed | P1 |
| LINT-ALL-021 | Evidence site opens offline | P1 | open reports/site/index.html and every page it links from disk with the network off | every page loads; no page loads a script, style or image from another host; no analytics tag | P1 |
| LINT-ALL-022 | Flaky tests | P1 | a pytest step of `scripts/verify.py` fails | its failed tests (at most 20) run once more; a test that passes then is listed as "flaky" in reports/summary.md and the step and the build still fail; a test that fails again keeps its failure | P1 |
| LINT-ALL-023 | Mutation score | P1 | `make mutation` (mutmut on backend/app/domain; weekly workflow) | exit 1 when fewer than 80% of mutants are killed; writes reports/mutation/summary.json | P1 |
| LINT-ALL-024 | Commit messages | P1 | `scripts/check_commit_msg.py` on valid/invalid subjects, git-generated subjects, comments and diff, body without blank line, empty message; hook, text and range modes | Conventional Commit with a task id accepted; each invalid subject rejected with a reason; exit codes per mode (P1-01) | P1 |
| LINT-ALL-025 | Demo report pages | P1 | `scripts/demo_tests.py` with JUnit files, missing JUnit, Sonar scan present/absent | counts; "not run"; index links every report with commit and date; summary lists suites and first failures; Sonar how-to or last scan | P1 |
| LINT-ALL-026 | Local helper scripts are safe | P1 | `scripts/_admin_creds.py` ensure twice; old published login; repo grep; `scripts/free_port.py` on our server, a foreign program | random values made once; old login replaced; old login text not in the repository; only AdBanao's own servers are stopped | P1 |
| LINT-ALL-027 | Check scripts fail safely | P1 | scripts/ai_smoke.py with a wrong password; scripts/big_photo_check.py with a failing step | exits non-zero without creating anything / stops at the failed step | P1 |
| LINT-ALL-028 | Order of the task ledger | P5 | read docs/agent/TASKS.md; also a small ledger with each kind of mistake | the numbers from P5 on are in order; no open task needs a later phase, a row below it, its own phase, a skipped or an unknown task; each open task has a section in its phase file; each proposed case has a free ID | P1 |
| LINT-ALL-029 | Version numbers of pictures and rules | P5 | compare the golden pictures, layout tables and check decisions with backend/tests/goldens/versions.json; change a picture, a colour, a decision | same fingerprint as recorded for RENDERER_VERSION and RULESET_VERSION; each change asks for a higher version | P1 |
| LINT-DOC-024 | Data model document | P3 | `python scripts/erd.py --check` | exit 0 when the diagram and migration list match the models and revisions; exit 1 with the difference otherwise | P1 |
