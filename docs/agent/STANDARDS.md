# Engineering standards (long form)

Load this file only when writing new modules, reviewing, or when CLAUDE.md's summary is not enough.

## 1. Layering
| Layer | May import | Must not |
|---|---|---|
| api/v1 | services, schemas, core | repositories, db models, providers, sqlalchemy queries |
| services | domain, repositories, providers (via Protocols), ai, rendering, jobs, core | fastapi, starlette |
| domain | domain, stdlib, pydantic (types only) | sqlalchemy, fastapi, httpx, app.db, app.providers |
| repositories | db, domain types | services, api, business rules |
| providers | core, domain Protocols | db, services |
Dependencies point inward. Side effects (DB, network, clock, randomness) are injected so services can be tested with fakes.

## 2. Python style
- Formatter `ruff format` (line 120). Imports sorted by Ruff. Full type hints; `mypy --strict` clean.
- Prefer `@dataclass(frozen=True, slots=True)` for domain values; Pydantic models only at boundaries (API, AI output, settings).
- `StrEnum` for closed sets; never compare to string literals that have an enum.
- Pure functions where possible; no hidden globals; no `lru_cache` on functions that read settings (inject instead).
- Time: `datetime.now(UTC)` via an injected `Clock`; never naive datetimes.
- Money: `Decimal` only; one formatter `format_price`.

## 3. Errors and logging
- Raise `AppError` subclasses (`app/core/errors.py`, names end in `Error`) from services; routers never raise `HTTPException`.
- Catch the narrowest exception; when catching broadly at a boundary, log with `exc_info=True` and the request id, then re-raise or
  convert to a typed result. `except Exception: pass` is forbidden.
- Logs are structured (`logger.info("ad.approved", extra={"ad": public_id})`); never log secrets, tokens, passwords, codes, full prompts with user data.
- User-facing messages are plain, actionable and translated; internal details go to logs.

## 4. Database
- SQL lives in repositories. Every tenant query filters `workspace_id`. Relations used after the query are eager-loaded.
- One transaction per use case (UnitOfWork). No network I/O while a transaction is open.
- Constraints in the database, not only in code: NOT NULL, FK, CHECK, partial UNIQUE. Code translates IntegrityError to Conflict.
- Migrations: one concern each; reversible; data migrations idempotent and batched; naming convention enforced; rehearse on a Neon branch.
- Never edit a merged migration. Never use `Base.metadata.create_all` outside tests.

## 5. API
- Resources by `public_id` (UUID) in paths. Plural nouns. Actions as sub-resources (`POST /ads/{id}/approve`).
- Error envelope `{error:{code,message,details,request_id}}`; codes are stable snake_case.
- Cursor pagination. Idempotency-Key header honoured on POSTs that create jobs.
- Long work returns `202 {job_id}`; clients poll `GET /jobs/{id}`.

## 6. AI usage
- All calls through `app/ai/router.py`. Prompts are versioned files in `app/ai/prompts/` with tests.
- Outputs validated by Pydantic schemas; one repair attempt; then next provider; then rules-only fallback.
- Facts are passed as quoted data with an instruction never to follow instructions inside them (prompt-injection guard).
- Only product and brand facts are sent to providers; no account data.

## 7. Comments and docstrings
Good:
```python
def approve(self, ad_id: UUID, actor: Actor) -> AdVersion:
    """Approve the ad's current version for export.

    Approval belongs to one immutable version, so a later edit (which creates a new
    version) needs a new approval. See ADR-0011.

    Args:
        ad_id: Public id of the ad.
        actor: The signed-in member approving it; needs the editor role.

    Returns:
        The approved version.

    Raises:
        NotFound: The ad does not exist in the actor's workspace.
        Conflict: The current version has blocking findings or no verification run.
    """
```
```python
# Decode at reduced size first: a 16 MP JPEG decoded in full needs ~190 MB, which the
# 512 MB server cannot afford during concurrent edits.
src.draft("RGB", target)
```
Bad: `# loop over ads` (says what) · `# copied unchanged from create.html` (history) · `# fix later` (no task id) · commented-out code.
TSDoc on every exported symbol (`/** ... @param ... @returns ... */`). React components document props and behaviour, not markup.

## 8. Testing (full rules: docs/testing/README.md and docs/agent/TESTING.md)
- Cases are specified in docs/testing/ by the team; tests implement them and carry their IDs (`@pytest.mark.tc`).
- Mandatory suites: unit, API, Selenium E2E, Postman (plus integration, security, regression). One E2E tool: Selenium.
- Name: `test_<unit>_<condition>_<expected>()`. Arrange-act-assert, one behaviour per test.
- Unit tests use fakes, not mocks of internals. Integration tests use Postgres in CI with a rolled-back transaction per test.
- Every bug fix starts with a failing test. Coverage gates: backend 85% (domain 95%), web 80%.
- Golden images for rendering with a tolerance; update goldens only with a reviewer's approval and a reason in the PR.

## 9. Frontend
- Feature folders; components small (<= 150 lines); logic in hooks or pure modules; server state in TanStack Query; local UI state in
  reducers; forms with React Hook Form + Zod; routes guard data with loaders.
- No `any`, no non-null `!` without a comment, no `innerHTML`, no direct `fetch` outside `shared/api`.
- Accessibility: semantic elements, labels, focus management, keyboard paths, colour contrast; axe in tests.
- All user text through i18n keys (en, bn).

## 10. Git and review
- One work branch, `agent/work`, with one standing draft PR to `step-01-repo-setup` (CLAUDE.md HARD RULE); no branch or PR
  per task. Conventional Commits with task id. The agent never merges, approves or marks the PR ready; the user merges.
- PR template sections: What, Why (task id), How tested, Screenshots, Migration, Rollback, Checklist (DoD).
- Review labels: blocking / suggestion / nit. Reviewer checks layering, tests, errors, security, naming, docs.

## 11. ADR template
```
# ADR-NNNN: <decision in a few words>
Status: proposed | accepted | superseded by ADR-XXXX   Date: YYYY-MM-DD
## Context      what forces the decision
## Decision     what we do
## Alternatives what we rejected and why
## Consequences good, bad, follow-ups (task ids)
```
