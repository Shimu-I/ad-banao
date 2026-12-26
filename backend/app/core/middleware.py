"""Plain ASGI middlewares (no extra copy of the request body): request id and access log, body size, headers."""

import json
import logging
import re
import secrets
import time
from dataclasses import dataclass
from http.cookies import CookieError, SimpleCookie

from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import error_body
from app.core.request_context import REQUEST_ID_HEADER, clean_request_id, request_id_var

access_log = logging.getLogger("app.access")

# Features no page uses; denying them means an injected script or a framed page cannot ask for them either.
PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=(), payment=(), usb=(), browsing-topics=()"
HSTS = "max-age=31536000; includeSubDomains"  # one year; no preload, which is hard to undo


def _route_template(scope: Scope) -> str | None:
    """The matched API route with its parameters unfilled (/api/v1/ads/{ad_id}), so lines can be grouped by route.

    FastAPI puts the route without the prefix of its router in the scope, so the prefix is taken from the path.
    None when no API route matched (a page, a file, an unknown address).
    """
    template: str | None = getattr(scope.get("route"), "path", None)
    if template is None:
        return None
    prefix = scope["path"].split("/")[: -template.count("/")]
    return "/".join(prefix) + template


class RequestIdMiddleware:
    """Gives every request an id, puts it on the response and logs one access line per request."""

    def __init__(self, app: ASGIApp) -> None:
        """Wrap the next ASGI app."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Handle one ASGI call: set the request id, pass the call on, add the header and log the access line."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        rid = clean_request_id(Headers(scope=scope).get(REQUEST_ID_HEADER))
        scope.setdefault("state", {})["request_id"] = rid  # error handlers outside this middleware read it here
        token = request_id_var.set(rid)
        started = time.perf_counter()
        status = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = rid
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            user_id = scope["state"].get("user_id")  # set by get_current_session
            # The path only: a query string can carry things that must not reach the logs.
            access_log.info(
                "%s %s -> %s in %s ms, user %s",
                scope["method"],
                scope["path"],
                status,
                duration_ms,
                "-" if user_id is None else user_id,
                extra={
                    "method": scope["method"],
                    "path": scope["path"],
                    "route": _route_template(scope),
                    "status": status,
                    "duration_ms": duration_ms,
                    "user_id": user_id,
                    "user_public_id": scope["state"].get("user_public_id"),
                },
            )
            request_id_var.reset(token)


class BodySizeLimitMiddleware:
    """Refuses request bodies over a limit with 413 before they are spooled to disk or memory.

    A declared Content-Length over the limit is answered at once without reading the body. A body sent without one
    (chunked) is counted while the app reads it, and reading stops as soon as it passes the limit.
    """

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        """Wrap the next ASGI app and refuse bodies over `max_bytes`."""
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Answer 413 for a declared oversize body, otherwise pass the call on with a counting `receive`."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        declared = Headers(scope=scope).get("content-length", "")
        if declared.isdigit() and int(declared) > self.max_bytes:
            await self._refuse(scope, send)
            return
        received = 0

        async def counting_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    # An HTTPException passes through FastAPI's body parsing, so the error handlers write the answer.
                    raise HTTPException(status_code=413, detail=self._detail())
            return message

        await self.app(scope, counting_receive, send)

    def _detail(self) -> str:
        return f"The request is larger than {self.max_bytes // (1024 * 1024)} MB."

    async def _refuse(self, scope: Scope, send: Send) -> None:
        request_id = scope.get("state", {}).get("request_id", "-")
        body = json.dumps(error_body(request_id, "too_large", self._detail())).encode()
        headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
        # Closing the connection tells the client to stop sending the rest of the body.
        headers.append((b"connection", b"close"))
        await send({"type": "http.response.start", "status": 413, "headers": headers})
        await send({"type": "http.response.body", "body": body})


class SecurityHeadersMiddleware:
    """Adds the security headers every response needs (P2-12, SEC-HDR-001).

    nosniff stops a browser from running an upload as a page or script; the Content-Security-Policy limits where
    scripts, styles, fonts and images may come from and, with frame-ancestors and X-Frame-Options, forbids framing
    the site; Referrer-Policy and Permissions-Policy trim what other sites learn and which browser features pages may
    ask for; HSTS (production only, where every address is HTTPS) keeps browsers on HTTPS. A header a route set
    itself is kept.
    """

    def __init__(self, app: ASGIApp, csp: str, hsts: bool) -> None:
        """Wrap the next ASGI app.

        Args:
            app: The next ASGI app.
            csp: The policy for the React app, the API and everything else.
            hsts: Send Strict-Transport-Security (production only).
        """
        self.app = app
        self.headers = {
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": csp,
            "X-Frame-Options": "DENY",  # for browsers that predate frame-ancestors
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Permissions-Policy": PERMISSIONS_POLICY,
        }
        if hsts:
            self.headers["Strict-Transport-Security"] = HSTS

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Pass the call on and add the headers to the response start."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        # The answer to an unexpected error is written outside this middleware; its handler reads the headers here.
        scope.setdefault("state", {})["security_headers"] = self.headers

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in self.headers.items():
                    headers.setdefault(name, value)
            await send(message)

        await self.app(scope, receive, send_with_headers)


CSRF_COOKIE = "csrf_token"
CSRF_HEADER = "X-CSRF-Token"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})


def _cookies(headers: Headers) -> dict[str, str]:
    jar: SimpleCookie = SimpleCookie()
    try:
        jar.load(headers.get("cookie", ""))
    except CookieError:
        return {}
    return {name: morsel.value for name, morsel in jar.items()}


@dataclass(frozen=True, slots=True)
class CsrfConfig:
    """What the CSRF check needs to know about the site.

    Attributes:
        session_cookie: Name of the sign-in cookie; a request without it is not checked for the token.
        allowed_origins: Origins other than the site's own that may send changes (the dev page on another port).
        origin_regex: Further allowed origins, for development only.
        secure: Mark the cookie Secure (production, where the site is HTTPS).
        domain: The cookie's domain, empty for the host only; matches the sign-in cookie's.
        protected_prefix: Only paths under it are checked, such as /api/v1.
    """

    session_cookie: str
    allowed_origins: tuple[str, ...]
    origin_regex: str | None
    secure: bool
    domain: str
    protected_prefix: str


class CsrfMiddleware:
    """Double-submit CSRF protection (P2-12, SEC-CSRF-001).

    Every response to a browser without one sets a `csrf_token` cookie that the page's script may read. A request
    that changes something (not GET, HEAD, OPTIONS) and carries the sign-in cookie must repeat the token in the
    `X-CSRF-Token` header. Another site can make the browser send the cookies but cannot read the token to copy it,
    so its forged request is answered 403. Requests without a sign-in cookie change nothing for a signed-in user
    (sign-up, sign-in, password reset) and pass; a request whose Origin is another site is refused either way.
    """

    def __init__(self, app: ASGIApp, config: CsrfConfig) -> None:
        """Wrap the next ASGI app and apply `config`."""
        self.app = app
        self.config = config
        self.origin_regex = re.compile(config.origin_regex) if config.origin_regex else None

    def _origin_ok(self, headers: Headers) -> bool:
        origin = headers.get("origin")
        if origin is None:
            return True  # not a browser cross-site request, or a same-site one that sends none
        host = headers.get("host", "")
        if origin.split("://", 1)[-1] == host:
            return True
        return origin in self.config.allowed_origins or bool(self.origin_regex and self.origin_regex.match(origin))

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Refuse an unsafe request without a matching token, otherwise pass it on and seed the cookie."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        cookies = _cookies(headers)
        token = cookies.get(CSRF_COOKIE)
        unsafe = scope["method"] not in SAFE_METHODS and scope["path"].startswith(self.config.protected_prefix)
        if unsafe:
            refusal = self._refusal(headers, cookies, token)
            if refusal:
                await self._refuse(scope, send, refusal, token is not None)
                return
        issued = None if token else secrets.token_urlsafe(32)

        async def send_with_cookie(message: Message) -> None:
            if issued and message["type"] == "http.response.start":
                MutableHeaders(scope=message).append("Set-Cookie", self._cookie(issued))
            await send(message)

        await self.app(scope, receive, send_with_cookie)

    def _refusal(self, headers: Headers, cookies: dict[str, str], token: str | None) -> str | None:
        if not self._origin_ok(headers):
            return "csrf_origin"
        if self.config.session_cookie not in cookies:
            return None
        sent = headers.get(CSRF_HEADER)
        if not token or not sent or not secrets.compare_digest(token.encode(), sent.encode()):
            return "csrf_failed"
        return None

    def _cookie(self, value: str) -> str:
        # Not HttpOnly on purpose: the page's script reads it to send the header. SameSite=Lax like the sign-in cookie.
        parts = [f"{CSRF_COOKIE}={value}", "Path=/", "SameSite=Lax"]
        if self.config.secure:
            parts.append("Secure")
        if self.config.domain:
            parts.append(f"Domain={self.config.domain}")
        return "; ".join(parts)

    async def _refuse(self, scope: Scope, send: Send, code: str, has_token: bool) -> None:
        message = "The request did not come from this site's own page. Reload the page and try again."
        request_id = scope.get("state", {}).get("request_id", "-")
        body = json.dumps(error_body(request_id, code, message)).encode()
        out = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
        if not has_token:  # a client that lost the cookie gets a new one with the refusal, so its retry can work
            out.append((b"set-cookie", self._cookie(secrets.token_urlsafe(32)).encode()))
        await send({"type": "http.response.start", "status": 403, "headers": out})
        await send({"type": "http.response.body", "body": body})
