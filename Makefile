# Everyday commands. Run `make help` to list them.
# .venv is the default. A checkout shared between Windows and Linux keeps the Linux environment in venv/ (.venv then
# holds the Windows one, with Scripts/ instead of bin/). CI passes PY=python (no virtual environment there).
ifeq ($(OS),Windows_NT)
VENV    ?= .venv
PY      ?= $(VENV)/Scripts/python.exe
else
VENV    ?= $(if $(wildcard .venv/bin/python),.venv,$(if $(wildcard venv/bin/python),venv,.venv))
PY      ?= $(VENV)/bin/python
endif
PIP     := $(VENV)/bin/pip
UV      ?= $(if $(wildcard $(VENV)/bin/uv),$(VENV)/bin/uv,uv)
RENOVATE_VERSION := 45
LYCHEE_VERSION := 0.24.2

.DEFAULT_GOAL := help

.PHONY: sonar-up sonar-token sonar
# Targets CI calls (P1-09: every CI job runs a make target, so local and CI runs are the same commands).
.PHONY: evaluate backup restore openapi messages erd blocklist s3-test-server image-check lock-check start-scripts-check commit-messages web-build page-shots
.PHONY: help setup test test-pg lint fix run db-up db-viewer admin admin-secret seed db-down clean demo-tests coverage lock renovate-check docs-links traceability verify-fast verify verify-e2e verify-security security-tools evidence evidence-site evidence-tools mutation goldens-review goldens-approve

help:  ## Show this list
	@grep -E '^[a-zA-Z0-9_-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-16s %s\n", $$1, $$2}'

setup:  ## Create .venv and install dependencies and hooks
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install --require-hashes -r backend/requirements-dev.txt
	$(PIP) install pre-commit
	$(VENV)/bin/pre-commit install
	@if [ ! -f .env ]; then cp .env.example .env; echo "Created .env: add your own keys"; fi

test:  ## Run all backend
	$(PY) -m pytest

coverage:  ## Backend tests with branch coverage; fails under 85% total or 95% for app/domain
	$(PY) -m pytest --cov --cov-report=term:skip-covered --cov-report=html:reports/coverage
	$(PY) scripts/check_coverage.py

verify-fast:  ## After each edit: format, lint, types, contracts, affected tests (testmon, vitest --changed); writes reports/summary.md
	$(PY) scripts/verify.py fast $(ARGS)

verify:  ## Before each commit: fast + all backend/web tests with coverage (PostgreSQL if Docker runs), audits, traceability
	$(PY) scripts/verify.py full $(ARGS)

verify-e2e:  ## Before UI/auth/ads/API PRs: Newman + Selenium (headless) against the local stack (started if down)
	$(PY) scripts/verify.py e2e $(ARGS)

verify-security:  ## Security-relevant tasks: the SEC-SCAN scanners (docs/testing/security.md); needs make security-tools and Docker
	$(PY) scripts/verify.py security $(ARGS)

s3-test-server:  ## Start a local S3 (moto) with the test bucket so the S3 storage tests run; stop: make s3-test-server ARGS=--stop
	$(PY) scripts/s3_test_server.py $(ARGS)

image-check:  ## Build the API image and run it with production settings against a throw-away PostgreSQL (needs Docker)
	$(PY) scripts/image_runtime_check.py --build

openapi:  ## Update tests/contract/openapi.json after an intended API change (the reviewer sees it in the diff)
	PYTHONPATH=backend $(PY) -m app.cli openapi --write

messages:  ## Update tests/contract/messages.json after changing a sentence of the API (the web app's tests read it)
	PYTHONPATH=backend $(PY) -m app.cli messages --write

erd:  ## Update the table diagram and migration list in docs/03-data-model.md after a schema change (CI checks them)
	$(PY) scripts/erd.py $(ARGS)

blocklist:  ## Fetch the newest list of disposable email domains (the workflow blocklist.yml does this every week)
	$(PY) scripts/refresh_blocklist.py

backup:  ## Back up DATABASE_URL to the bucket in BACKUP_S3_*, all from the environment (docs/07-operations.md)
	$(PY) scripts/backup_db.py backup

restore:  ## Restore a backup into the empty database RESTORE_DATABASE_URL; NAME= picks one (default: the newest)
	$(PY) scripts/backup_db.py restore $(NAME)

lock-check:  ## Fail when a backend/requirements*.txt is not the compiled form of its .in (compiled copies in reports/lock/)
	UV="$(UV)" sh scripts/check_locks.sh

start-scripts-check:  ## The one-command start on a fresh database: DATABASE_KIND=postgres (default) or sqlite
	./scripts/check_start_scripts.sh "$${DATABASE_KIND:-postgres}"

commit-messages:  ## Conventional Commits + task id for TITLE (text) and RANGE (base..head), both read from the environment
	@if [ -n "$$TITLE" ]; then $(PY) scripts/check_commit_msg.py --text "$$TITLE"; fi
	@if [ -n "$$RANGE" ]; then $(PY) scripts/check_commit_msg.py --range "$$RANGE"; fi

web-build:  ## Install web/ from its lock file and build web/dist (fails when package-lock.json is missing)
	@test -f web/package-lock.json || { echo "web/package-lock.json is missing: run npm install in web/ and commit it"; exit 1; }
	npm --prefix web ci
	npm --prefix web run build

page-shots:  ## Open every page and save a picture (API at :8000 with the demo accounts; SHOTS_ADMIN_* for the admin pages)
	$(PY) scripts/page_shots.py

security-tools:  ## Download osv-scanner, gitleaks, Trivy and Hadolint (pinned, SHA-256 checked) into .tools/bin
	sh scripts/install_security_tools.sh

evidence:  ## verify + verify-e2e, then the evidence site in reports/site/ (opens offline; needs make evidence-tools)
	$(PY) scripts/verify.py evidence $(ARGS)

evidence-site:  ## Rebuild reports/site/ from the reports already on disk (no tests run)
	$(PY) scripts/evidence_site.py $(ARGS)

evidence-tools:  ## Install the Allure 3 report generator (pinned, lockfile) into tools/allure/node_modules
	npm ci --prefix tools/allure --no-audit --no-fund

mutation:  ## Weekly: mutmut on backend/app/domain, fails under 80% killed; reports/mutation/ (Linux/WSL; slow)
	$(PY) scripts/mutation_score.py $(ARGS)

goldens-review:  ## List changed golden images and write reports/goldens/review.html (after the golden test failed)
	$(PY) scripts/approve_goldens.py

goldens-approve:  ## Make the reviewed candidates the golden images: make goldens-approve REASON="why they changed"
	$(PY) scripts/approve_goldens.py --approve --reason "$(REASON)"

evaluate:  ## The 50 briefs through the ad steps with a stand-in AI: reports/evaluation/. Real AI services: make evaluate ARGS=--real
	$(PY) scripts/evaluate.py $(ARGS)

demo-tests:  ## Evaluator mode: unit, API, Newman, Selenium (visible), then reports/index.html. On Windows: .venv/Scripts/python scripts/verify.py demo
	$(PY) scripts/verify.py demo $(ARGS)

traceability:  ## Every due catalogue case has a test, every test a known case ID; writes reports/traceability.html. Preview: make traceability ARGS="--phase P1"
	$(PY) scripts/traceability.py $(ARGS)

lint:  ## Ruff (lint, format, docstrings), mypy, layer contracts (lint-imports) and `TODO` tags
	$(VENV)/bin/ruff check backend scripts
	$(VENV)/bin/ruff format --check backend scripts
	$(VENV)/bin/mypy
	PYTHONPATH=backend $(VENV)/bin/lint-imports
	$(PY) scripts/check_todos.py

lock:  ## Recompile backend/requirements*.txt after editing a .in file (keeps existing pins)
	cd backend && UV=../$(VENV)/bin/uv sh ../scripts/compile_locks.sh

renovate-check:  ## Validate .github/renovate.json with Renovate's own validator (downloads Renovate via npx)
	npx --yes --package renovate@$(RENOVATE_VERSION) -- renovate-config-validator --strict .github/renovate.json

docs-links:  ## Check links and anchors in the Markdown docs (lychee in Docker, offline; config in lychee.toml)
	MSYS_NO_PATHCONV=1 docker run --rm -v "$(CURDIR):/input" -w /input lycheeverse/lychee:$(LYCHEE_VERSION) --config lychee.toml './**/*.md'

fix:  ## Auto-fix what ruff can fix and format the code
	$(VENV)/bin/ruff check --fix backend scripts
	$(VENV)/bin/ruff format backend scripts

run:  ## Start the API at http://localhost:8000 (docs at /docs)
	cd backend && ../$(VENV)/bin/uvicorn app.main:app --reload

test-pg: db-up  ## Run all tests on PostgreSQL (Docker). Creates the adbanao_test database if needed
	@docker compose exec -T db psql -U adbanao -d postgres -c "create database adbanao_test" >/dev/null 2>&1 || true
	TEST_DATABASE_URL=postgresql://adbanao:adbanao@localhost:5432/adbanao_test $(PY) -m pytest -ra

db-up:  ## Start local PostgreSQL with Docker
	docker compose up -d db

db-viewer:  ## Start the web database viewer at http://localhost:8080, or ADMINER_PORT=8081 make db-viewer
	docker compose up -d db adminer

admin:  ## Make an existing user an admin (asks for a secret word): make admin EMAIL=you@example.com
	cd backend && ../$(VENV)/bin/python -m app.cli make-admin $(EMAIL)

admin-secret:  ## Change an admin's secret word: make admin-secret EMAIL=you@example.com
	cd backend && ../$(VENV)/bin/python -m app.cli set-secret $(EMAIL)

seed:  ## Create the demo users and the demo admin (the API must be running)
	$(PY) scripts/seed_demo.py

migrate:  ## Create or upgrade the database tables (Alembic)
	cd backend && ../$(VENV)/bin/alembic upgrade head

db-down:  ## Stop local PostgreSQL
	docker compose down

clean:  ## Remove caches
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -rf .pytest_cache .ruff_cache .mypy_cache .import_linter_cache

start:  ## One command: fix ports, migrate, set admin, run everything
	./start-adbanao.sh

stop:  ## Free port 8000
	./stop-adbanao.sh

sonar-up:  ## Start the local SonarQube server at http://localhost:9000 (compose.sonar.yml; about 2 GB RAM)
	docker compose -f compose.sonar.yml up -d

sonar-token:  ## First time: set the SonarQube admin password and create SONAR_TOKEN, both written to .env
	sh scripts/sonar.sh token

sonar:  ## Backend + web coverage, then a SonarQube scan; dashboard at http://localhost:9000/dashboard?id=adbanao
	sh scripts/sonar.sh
