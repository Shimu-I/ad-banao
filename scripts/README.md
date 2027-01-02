# Scripts

| File | What it does |
| --- | --- |
| `check_my_machine.sh` | Runs every check on your computer and writes `my-test-report.txt` (see docs/archive/20-test-on-your-pc.md) |
| `smoke_test.py` | Tries the running API like a user |
| `e2e_admin.py` | Admin console checks over HTTP (privileges, suspend, activity log, CSV) |
| `page_shots.py` | Selenium screenshots of every React page at several window sizes: fits the window, no script errors |
| `seed_demo.py` | Creates three demo users (see docs/archive/35-demo-accounts.md). Safe to run again |
| `check_commit_msg.py` | Checks Conventional Commit subjects with a task id (commit-msg hook and CI) |
| `check_coverage.py` | Coverage gates: 85% backend, 95% `app/domain` (`make coverage`) |
| `compile_locks.sh` | Compiles `backend/requirements*.txt` from the `.in` files (`make lock`) |
| `erd.py` | Writes the table diagram and the migration list in `docs/03-data-model.md` from the models and the Alembic revisions (`make erd`; `--check` in every verify run) |
| `refresh_blocklist.py` | Fetches the newest disposable email domains into `backend/app/data` and refuses a list that would lock out real people (`make blocklist`; weekly in `blocklist.yml`) |
| `postman_schemas.py` | Writes the Postman collection's `schema_*` variables from the API's OpenAPI (`--check` reports drift) |
| `security_gate.py` | Runs one security scanner and applies its gate and the accepted exceptions (`make verify-security`) |
| `check_image.py` | Sends one request from the built API image to a fake provider, with no network (P1-22, REG-018; `make verify-security`) |
| `image_runtime_check.py` | Runs the API image with production settings against a throw-away PostgreSQL and checks pages, health, accounts, uploads and unsafe settings (`make image-check`; CI docker-image job) |
| `s3_test_server.py` | Starts (or `--stop`s) a local S3 server (moto) with the test bucket so the S3 storage tests run (`make s3-test-server`) |
| `backup_db.py` | Backs up the whole database to a bucket (7 daily, 4 weekly), lists the backups, and restores one into an empty database (`make backup`, `make restore`; nightly in `backup.yml`) |
| `install_pg_client.sh` | Installs the PostgreSQL 19 client tools on a GitHub runner (`pg_dump` must be as new as the server) |
| `check_locks.sh` | Fails when a `backend/requirements*.txt` is not the compiled form of its `.in`; compiled copies in `reports/lock/` (`make lock-check`) |
| `install_security_tools.sh` | Downloads osv-scanner, gitleaks, Trivy and Hadolint, pinned and checksum-checked (`make security-tools`) |
| `approve_goldens.py` | Approval step for golden images: review page, then copy candidates and log who approved and why (`make goldens-review`, `make goldens-approve`) |
| `mutation_score.py` | Runs mutmut on `backend/app/domain` and fails under 80% killed; `reports/mutation/` (`make mutation`) |
| `evidence_site.py` | Builds the evidence site `reports/site/` from `reports/` (Allure, coverage, traceability, Newman, Schemathesis, security; opens offline) (`make evidence`, `make evidence-site`) |
| `evaluate.py` | Sends the 50 briefs of `backend/tests/evaluation/` through the ad steps and writes how many AI replies were valid, how long it took, and what the checks found and repaired (`make evaluate`; `ARGS=--real` asks the real services, `--ask plan` runs one AI step, `--plans FILE` uses earlier plans, `--raters 8` writes sheets for people) |
| `evaluation_set.py`, `evaluation_checks.py`, `evaluation_rating.py` | Parts of `evaluate.py`: the briefs; the checks and the errors put in; the pictures and sheets for raters |
| `demo_tests.py` | Evaluator run: unit, API, Newman, Selenium, then `reports/index.html` (`make demo-tests`) |
| `sonar_report.py` | After a SonarQube scan (`make sonar`): saves `reports/sonar/summary.json` and rebuilds `reports/index.html` with its SonarQube section |

`archive/` holds retired scripts that read the old trackers (`update_tracker.py`, `export_jira_csv.py`,
`create_github_issues.py`). They are kept unchanged and no longer run: the task ledger is the only tracker (P1-07).
