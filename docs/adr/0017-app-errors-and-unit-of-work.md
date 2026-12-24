# ADR 0017: Application errors instead of HTTP exceptions; a unit of work that publishes events after commit

Status: proposed (2026-12-25, agent, task P2-03). Becomes accepted when the owner merges the P2-03 pull request.

## Context
Routers raised about 95 `HTTPException`s with status numbers and ad hoc `detail` shapes, so the moved use cases
(services, P2-05..07) would have carried HTTP types with them. Transactions were committed wherever a route chose,
sometimes several times per request, and activity rows were written inside the same flow.

## Decision
- `app/core/errors.py` defines `AppError(message, *, code=None, details=None)` with a class-level `status` and
  default `code`. The subclasses are `BadRequestError` 400, `UnauthorizedError` 401, `ForbiddenError` 403,
  `NotFoundError` 404, `ConflictError` 409, `PayloadTooLargeError` 413, `ValidationFailedError` 422,
  `RateLimitedError` 429 (`retry_after`, sent as Retry-After), `QuotaExceededError` 429, `UpstreamError` 502 and
  `UnavailableError` 503.
- The class names end in `Error`, because the project's lint rule N818 requires it. The AC's names (`NotFound`,
  `Conflict`, ...) map one to one. 400, 413 and 502 were already in use and get their own classes, so no status changes.
- One handler renders an `AppError` into today's body, `{"detail", "code", "request_id"}`. `detail` is the message,
  or `{"code", "message", **details}` when the error names its code or carries details, which is exactly the shape the
  routes sent before. Existing tests and pages see no change. The envelope change is P2-14's.
- No router or dependency raises `HTTPException`. The Starlette handler stays for framework 404/405 answers.
- `app/repositories/base.py`: generic `Repository[T]` (get, add, delete) on the unit of work's session; it never commits.
- `app/services/uow.py`: `UnitOfWork(session_factory, publish)` as a context manager. `commit()` commits, then hands
  the recorded `DomainEvent`s (app/domain/events.py) to `publish`. Leaving the block without `commit()`, or with an
  exception, rolls back and drops the events (IT-UOW-001).

## Alternatives
- Keep `HTTPException` and convert later: services moved in P2-05..07 would import FastAPI.
- One generic `AppError(status=...)` without subclasses: callers would still pick HTTP status numbers.
- Commit on clean exit: a use case that forgets to commit would persist half-validated work. Explicit commit is safer.

## Consequences
- Services can raise domain-level errors without HTTP knowledge, and P2-14 can change the envelope in one place.
- Event publishing after commit is exercised by IT-UOW-002 once AdService.approve exists (P2-05). Until then only the
  rollback path has a test.
- Routers still commit through `get_db` sessions; they move onto the unit of work with their services (P2-05..07).
