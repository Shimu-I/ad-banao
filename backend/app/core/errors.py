"""Application errors and the one error format for every failure.

    {"detail": <message or details>, "code": "<machine readable>", "request_id": "<id>"}

Services and routers raise `AppError` subclasses (`NotFoundError`, `ConflictError`, ...), never an HTTP exception;
one handler turns them into the body above with the class's status. `detail` is the plain message, or, when the error
names its own code or carries details, `{"code": ..., "message": ..., **details}`, as the pages read it today.
`request_id` is the same id as the X-Request-ID response header and the log lines.
"""

import logging
from collections.abc import Mapping
from typing import Any, ClassVar

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.request_context import REQUEST_ID_HEADER, request_id_var

log = logging.getLogger("app.errors")

_CODES = {
    400: "bad_request",
    401: "not_signed_in",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "too_large",
    415: "unsupported_media_type",
    422: "invalid_request",
    429: "rate_limited",
    503: "unavailable",
}
INTERNAL_MESSAGE = "Something went wrong on our side. If you ask for help, quote the request id."


class AppError(Exception):
    """A failure the user can be told about: a stable code, a message and the status that goes with the class.

    Args:
        message: What went wrong, in words for the user.
        code: The machine-readable code. When given, `detail` becomes `{"code", "message", **details}`;
            otherwise the code comes from the class (`not_found`, `conflict`, ...) and `detail` is the message.
        details: Extra fields for the page (for example `issues`); they also make `detail` a dict.
    """

    status: ClassVar[int] = 500
    default_code: ClassVar[str] = "internal_error"

    def __init__(self, message: str, *, code: str | None = None, details: Mapping[str, object] | None = None) -> None:
        """Keep the message, the code (given or the class default) and the details."""
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.named = code is not None
        self.details = dict(details or {})

    @property
    def detail(self) -> object:
        """The `detail` field of the error body."""
        if not (self.named or self.details):
            return self.message
        head: dict[str, object] = {"code": self.code} if self.named else {}
        return {**head, "message": self.message, **self.details}

    def headers(self) -> dict[str, str] | None:
        """Extra response headers this error needs; none by default."""
        return None


class BadRequestError(AppError):
    """The request cannot be used as sent (an expired link, a bad file)."""

    status = 400
    default_code = "bad_request"


class UnauthorizedError(AppError):
    """Not signed in, or the sign-in is no longer valid."""

    status = 401
    default_code = "not_signed_in"


class ForbiddenError(AppError):
    """Signed in, but not allowed to do this."""

    status = 403
    default_code = "forbidden"


class NotFoundError(AppError):
    """The thing does not exist, or belongs to someone else."""

    status = 404
    default_code = "not_found"


class ConflictError(AppError):
    """The request clashes with the current state (a duplicate name, an ad that is not approved)."""

    status = 409
    default_code = "conflict"


class PayloadTooLargeError(AppError):
    """The upload is bigger than allowed."""

    status = 413
    default_code = "too_large"


class ValidationFailedError(AppError):
    """The values are well formed but not acceptable (a product that is not ready, inappropriate text)."""

    status = 422
    default_code = "invalid_request"


class RateLimitedError(AppError):
    """Too many requests in a short time; `retry_after` says how many seconds to wait.

    Args:
        message: What to tell the user.
        retry_after: Seconds until the next try may succeed; sent as the Retry-After header when given.
        code: As for AppError.
        details: As for AppError.
    """

    status = 429
    default_code = "rate_limited"

    def __init__(
        self,
        message: str,
        *,
        retry_after: int | None = None,
        code: str | None = None,
        details: Mapping[str, object] | None = None,
    ) -> None:
        """Keep the wait time as well as the message."""
        super().__init__(message, code=code, details=details)
        self.retry_after = retry_after

    def headers(self) -> dict[str, str] | None:
        """Retry-After, when the wait is known."""
        return None if self.retry_after is None else {"Retry-After": str(self.retry_after)}


class QuotaExceededError(RateLimitedError):
    """A daily allowance is used up (AI backgrounds, reports); it resets the next day."""


class UpstreamError(AppError):
    """An outside service (an AI provider) failed to answer."""

    status = 502
    default_code = "http_502"


class UnavailableError(AppError):
    """A feature or dependency is not available right now (not set up, database down)."""

    status = 503
    default_code = "unavailable"


class ErrorBody(BaseModel):
    """The one error body, as the OpenAPI document describes every error answer."""

    detail: Any  # a message, a list of field problems (422), or {"code", "message", ...} from a route
    code: str
    request_id: str


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorBody, "description": "The request is not valid; `detail` names the problems."},
    "default": {"model": ErrorBody, "description": "Any other error, such as 401, 403, 404, 409, 413, 429 or 503."},
}
"""Responses documented on every router, so the OpenAPI document matches what the handlers send."""


def _rid(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


def error_body(request: Request, detail: object, code: str) -> dict[str, Any]:
    """Build the one error body: detail, code and request id."""
    return {"detail": detail, "code": code, "request_id": _rid(request)}


def _code_for(status: int, detail: object) -> str:
    if isinstance(detail, dict) and isinstance(detail.get("code"), str):
        code: str = detail["code"]  # routes that already name their problem keep their own code
        return code
    return _CODES.get(status, f"http_{status}")


def install_error_handlers(app: FastAPI) -> None:
    """Register handlers so every error, including bugs, answers with the one error body."""

    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(error_body(request, exc.detail, exc.code), status_code=exc.status, headers=exc.headers())

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            error_body(request, exc.detail, _code_for(exc.status_code, exc.detail)),
            status_code=exc.status_code,
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(error_body(request, jsonable_encoder(exc.errors()), "validation_error"), status_code=422)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        # This runs outside RequestIdMiddleware, which has already let go of the id.
        token = request_id_var.set(_rid(request))
        try:
            log.exception("unhandled error on %s %s", request.method, request.url.path)
        finally:
            request_id_var.reset(token)
        return JSONResponse(
            error_body(request, INTERNAL_MESSAGE, "internal_error"),
            status_code=500,
            # This response skips the middleware, so the headers they would set are added here.
            headers={**getattr(request.state, "security_headers", {}), REQUEST_ID_HEADER: _rid(request)},
        )
