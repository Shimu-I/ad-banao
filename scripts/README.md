# Scripts

| File | What it does |
| --- | --- |
| `check_my_machine.sh` | Runs every check on your computer and writes `my-test-report.txt` (see docs/20-test-on-your-pc.md) |
| `smoke_test.py` | Tries the running API like a user |
| `e2e_auth.py` | Browser test of sign up, sign in, profile, sign out |
| `seed_demo.py` | Creates three demo users (see docs/35-demo-accounts.md). Safe to run again |
| `check_commit_msg.py` | Checks Conventional Commit subjects with a task id (commit-msg hook and CI) |
| `check_coverage.py` | Coverage gates: 85% backend, 95% `app/domain` (`make coverage`) |
| `compile_locks.sh` | Compiles `backend/requirements*.txt` from the `.in` files (`make lock`) |
| `demo_tests.py` | Evaluator run: unit, API, Newman, Selenium, then `reports/index.html` (`make demo-tests`) |

`archive/` holds retired scripts that read the old trackers (`update_tracker.py`, `export_jira_csv.py`,
`create_github_issues.py`). They are kept unchanged and no longer run: the task ledger is the only tracker (P1-07).
