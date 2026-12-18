<!-- Title: Conventional Commit with the task id, e.g. `fix(ai): default Groq model to gpt-oss-120b (P0-01)`.
     The squash-merge commit uses this title; CI checks it (scripts/check_commit_msg.py). -->

## What
<!-- Task id from docs/agent/TASKS.md and what changed, in a few bullets. -->
- Task:
-

## Why
<!-- The problem or acceptance criterion this meets (docs/agent/phases/P<n>.md). -->

## How tested
<!-- Catalogue case ids (docs/testing/) and the commands you ran, with results. Say plainly what was not run. -->
- Cases:
- [ ] `make verify` green (read `reports/summary.md`)
- [ ] `make verify-e2e` (UI, auth, ads or API shape changed)
- [ ] `make verify-security` (auth, sessions, uploads, permissions, headers or dependencies changed)
- Not run:

## Screenshots
<!-- Before and after for any UI change, desktop and mobile. Delete if there is no UI change. -->

## Migration
<!-- None, or: revision id, what it changes, and that `alembic downgrade -1` was tested. -->
- [ ] No schema change
- [ ] Migration added; upgrade and `alembic downgrade -1` tested locally

## Rollback
<!-- How to undo this if it misbehaves after merge: revert the commit, a flag to turn off, data to restore. -->

## Checklist
- [ ] One task, one purpose; nothing outside its scope
- [ ] No secrets, keys or personal data in code, logs, prompts or screenshots
- [ ] No new suppressions (`noqa`, `type: ignore`, skip, xfail) without a task id
- [ ] Docs, docstrings and an ADR (if a decision was made) updated; the task's ledger row updated
- [ ] Faculty suggestions considered (new ones become task rows)
- [ ] Invariants in CLAUDE.md still hold (photo and price untouched by AI, approval per version, grounding, fallbacks)
