# Agent testing protocol (mandatory, every task)

The test cases are specified by the team in `docs/testing/*.md`. You implement them; you never invent the expected results.

## Loop for every change
1. Find the catalogue cases for the task: `rg -n "<task area or id>" docs/testing/` (read only matching rows).
2. Write the tests for those cases first, tagged with their IDs (`@pytest.mark.tc("API-APPR-001")`). Run them: they must fail
   for the right reason.
3. Implement until they pass.
4. Run `make verify-fast` after each meaningful edit (< 60 s; only affected tests).
5. Before committing, run `make verify`. Before opening a PR that touches UI, auth, ads, or API shape, also run `make verify-e2e`.
   Security-relevant tasks (auth, sessions, uploads, permissions, headers, dependencies): also `make verify-security`.
6. Read only `reports/summary.md`. Open a full log or report only for a named failing test, and only the lines around it.

## Hard rules
- Never change a case's Expected column, delete a case, or skip/xfail a due P1 case. If a case looks wrong, stop and ask;
  propose the change as a separate PR touching only `docs/testing/` (needs human approval).
- Never edit an existing test to make it pass unless the catalogue changed in an approved PR. Never lower a coverage or
  security threshold. Never add `# noqa`, `# type: ignore`, `pytest.mark.skip`, `xfail`, or scanner suppressions without a task id
  and a human-approved catalogue/security exception row.
- Every bug you find (yours or existing): add a `REG-NNN` row with a failing test first, then fix.
- Tests are deterministic: no real network, clock via fixture, random seeded, unique data per test. Flaky = failing.
- New behaviour with no catalogue case: stop and ask for the case, or propose rows (status `proposed`) in the PR description.
  Do not ship untested behaviour.

## Reading results cheaply
- `reports/summary.md`: suite, passed, failed, skipped, duration, first 10 failures as `ID | file:line | one-line reason`.
- `reports/junit/*.xml` and HTML reports are for CI and evaluators; do not read them in full.
- If the same failure persists after 2 fix attempts, stop and report it with the summary line instead of trying more variants.

## Commands
| Command | When |
|---|---|
| `make verify-fast` | after each edit |
| `make verify` | before every commit |
| `make verify-e2e` | before PRs touching UI/auth/ads/API |
| `make verify-security` | security-relevant tasks; CI runs it on every PR anyway |
| `pytest -m "tc('UT-NORM-004')"` via `pytest --tc UT-NORM-004` | run one case |
| `make evidence` | only when asked (builds the evaluator site) |
All of these call `scripts/verify.py` (P1-12). Steps whose tool comes with a later task show as pending in the summary.
