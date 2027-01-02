"""Application errors and the one error format for every failure.

    {"error": {"code": "<stable name>", "message": "<for the user>", "details": <extra or null>, "request_id": "<id>",
               "words": {"code": "<name of the sentence>", "values": {...}}}}

Services and routers raise `AppError` subclasses (`NotFoundError`, `ConflictError`, ...), never an HTTP exception;
one handler turns them into the body above with the class's status. `details` is an object with extra fields for the
page (such as `issues`), or the list of field problems when a request does not fit its schema (422 `validation_error`).
`request_id` is the same id as the X-Request-ID response header and the log lines. `words` lets a page say the message
in its own language (ADR 0063); each problem of a form has its own.
"""

import logging
from collections.abc import Mapping
from http import HTTPStatus
from typing import Any, ClassVar

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.request_context import REQUEST_ID_HEADER, request_id_var
from app.domain.sentences import SENTENCES, Said, Words, say, words_of
from app.schemas.words import MessageWords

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
INVALID_MESSAGE = say("form.invalid")
INTERNAL_MESSAGE = say("server.error")


class AppError(Exception):
    """A failure the user can be told about: a stable code, a message and the status that goes with the class.

    Args:
        message: What went wrong, in words for the user.
        code: The machine-readable code; without one it comes from the class (`not_found`, `conflict`, ...).
        details: Extra fields for the page (for example `issues`).
    """

    status: ClassVar[int] = 500
    default_code: ClassVar[str] = "internal_error"

    def __init__(self, message: Said, *, code: str | None = None, details: Mapping[str, object] | None = None) -> None:
        """Keep the message, the code (given or the class default) and the details."""
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.details = dict(details) if details else None

    @property
    def words(self) -> Words | None:
        """The code and values of the message."""
        return words_of(self.message)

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
        message: Said,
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


class ErrorInfo(BaseModel):
    """What went wrong: a stable code, a message for the user, extra details and the id to quote."""

    code: str
    message: str
    details: dict[str, Any] | list[Any] | None  # a list only for validation_error: the problems, field by field
    request_id: str
    words: MessageWords | None = None


class ErrorBody(BaseModel):
    """The one error body, as the OpenAPI document describes every error answer."""

    error: ErrorInfo


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorBody, "description": "The request is not valid; `error.details` names the problems."},
    "default": {"model": ErrorBody, "description": "Any other error, such as 401, 403, 404, 409, 413, 429 or 503."},
}
"""Responses documented on every router, so the OpenAPI document matches what the handlers send."""


def _rid(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


def error_body(request_id: str, code: str, message: str, details: object = None) -> dict[str, Any]:
    """Build the one error body; also used by the middlewares, which answer without a handler."""
    error = {"code": code, "message": message, "details": details, "request_id": request_id, "words": words_of(message)}
    return {"error": error}


def _http_error_body(request: Request, exc: StarletteHTTPException) -> dict[str, Any]:
    """The body for an HTTP exception of the framework, or of a route that names its problem in a dict."""
    detail: object = exc.detail
    code = _CODES.get(exc.status_code, f"http_{exc.status_code}")
    if not isinstance(detail, dict):
        known = SENTENCES.get(f"http.{exc.status_code}") == detail
        return error_body(_rid(request), code, say(f"http.{exc.status_code}") if known else str(detail))
    rest = dict(detail)
    code, message = rest.pop("code", code), rest.pop("message", HTTPStatus(exc.status_code).phrase)
    return error_body(_rid(request), code, message, rest or None)


_FORM_PROBLEMS = {
    "enum": "choice",
    "literal_error": "choice",
    "extra_forbidden": "unknown_field",
    "string_pattern_mismatch": "pattern",
    "string_type": "text",
    **dict.fromkeys(
        ("int_type", "int_parsing", "int_from_float", "float_type", "float_parsing", "decimal_type", "decimal_parsing"),
        "number",
    ),
    **dict.fromkeys(("date_type", "date_parsing", "date_from_datetime_parsing"), "date"),
}
"""Kinds of Pydantic problems that share a sentence; the others have one of their own name, or none."""


def _problem_words(problem: Mapping[str, Any]) -> Words | None:
    """The words for one problem of a form: those of our own validators, or of the kind that Pydantic names."""
    context, kind = problem.get("ctx") or {}, problem["type"]
    own = context.get("error")
    if isinstance(own, Exception) and own.args:
        return words_of(own.args[0])
    code = f"invalid.{_FORM_PROBLEMS.get(kind, kind)}"
    if code not in SENTENCES:
        return words_of(problem.get("msg"))
    template = SENTENCES[code]
    return {"code": code, "values": {name: value for name, value in context.items() if f"{{{name}}}" in template}}


def install_error_handlers(app: FastAPI) -> None:
    """Register handlers so every error, including bugs, answers with the one error body."""

    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError) -> JSONResponse:
        body = error_body(_rid(request), exc.code, exc.message, exc.details)
        return JSONResponse(body, status_code=exc.status, headers=exc.headers())

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            _http_error_body(request, exc),
            status_code=exc.status_code,
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        problems = jsonable_encoder([{**one, "words": _problem_words(one)} for one in exc.errors()])
        body = error_body(_rid(request), "validation_error", INVALID_MESSAGE, problems)
        return JSONResponse(body, status_code=422)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        # This runs outside RequestIdMiddleware, which has already let go of the id.
        token = request_id_var.set(_rid(request))
        try:
            log.exception("unhandled error on %s %s", request.method, request.url.path)
        finally:
            request_id_var.reset(token)
        return JSONResponse(
            error_body(_rid(request), "internal_error", INTERNAL_MESSAGE),
            status_code=500,
            # This response skips the middleware, so the headers they would set are added here.
            headers={**getattr(request.state, "security_headers", {}), REQUEST_ID_HEADER: _rid(request)},
        )
