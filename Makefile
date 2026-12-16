# Everyday commands. Run `make help` to list them.
VENV    := .venv
PY      := $(VENV)/bin/python
PIP     := $(VENV)/bin/pip
RENOVATE_VERSION := 45
LYCHEE_VERSION := 0.24.2

.DEFAULT_GOAL := help
.PHONY: help setup test test-pg lint fix run db-up db-viewer admin admin-secret seed db-down clean demo-tests coverage lock renovate-check docs-links

help:  ## Show this list
	@grep -E '^[a-zA-Z_-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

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

demo-tests:  ## Evaluator mode: unit, API, Newman, Selenium (visible), then reports/index.html. On Windows: .venv/Scripts/python scripts/demo_tests.py
	$(PY) scripts/demo_tests.py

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

stop:  ## Free ports 8000 and 5173
	./stop-adbanao.sh
