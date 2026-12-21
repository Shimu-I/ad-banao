"""The FastAPI app: middleware, error handlers, routers, the React app at /next and the old pages at /."""

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from http import HTTPStatus
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import Scope

from app.api.v1 import account, admin, ads, auth, brands, health, notifications, products, reports, testing
from app.api.v1.deps import SESSION_COOKIE
from app.bootstrap_admin import ensure_admin
from app.core.config import ENV_FILE, check_production_settings, get_settings
from app.core.errors import ERROR_RESPONSES, install_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import (
    BodySizeLimitMiddleware,
    CsrfConfig,
    CsrfMiddleware,
    RequestIdMiddleware,
    SecurityHeadersMiddleware,
)
from app.core.request_context import REQUEST_ID_HEADER
from app.core.security_policy import app_csp, is_legacy_page, legacy_csp
from app.db import models  # noqa: F401  (importing registers the tables on Base)
from app.db.session import Base, SessionLocal, engine
from app.demo import seed_demo
from app.domain.images import MAX_BYTES


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Prepare the app at start-up: tables outside production, demo data and the bootstrap admin when configured."""
    # Development and tests build tables directly. Production uses `alembic upgrade head`.
    if get_settings().app_env != "production":
        Base.metadata.create_all(bind=engine)
    if get_settings().seed_demo:
        with SessionLocal() as db:
            seed_demo(db)
    cfg = get_settings()
    if cfg.admin_bootstrap_email:
        with SessionLocal() as db:
            ensure_admin(db, cfg.admin_bootstrap_email, cfg.admin_bootstrap_password, cfg.admin_bootstrap_secret_word)
    yield


class SPAStaticFiles(StaticFiles):
    """Serves the built React app.

    A path with no file (a page route such as /next/profile) gets index.html, so the app's router can handle it.
    A missing asset (a path with a file extension) is still a real 404.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        """Serve the file, or index.html for a page route without a file so the app's router can handle it."""
        try:
            response = await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code == HTTPStatus.NOT_FOUND and "." not in Path(path).name:
                return _page_headers(await super().get_response("index.html", scope), "index.html")
            raise
        return _page_headers(response, path)


def _page_headers(response: Response, path: str) -> Response:
    """Set the cache rules for the built app.

    Files under assets/ have a hash in their name and never change, so the browser keeps them for a year. The page
    itself (index.html) is checked every time, so a new deploy shows up at once.
    """
    if path.startswith("assets/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif path in ("", ".", "index.html") or path.endswith(".html") or "." not in Path(path).name:
        response.headers["Cache-Control"] = "no-cache"
    return response


# When the React app is built, the old page addresses lead to it. The hash (#signin) is kept by the browser.
LEGACY_PAGE_REDIRECTS = {
    "/": "/next/",
    "/index.html": "/next/",
    "/profile.html": "/next/profile",
    "/dashboard.html": "/next/dashboard",
    "/create.html": "/next/create",
    "/admin.html": "/next/admin",
    "/admin-login.html": "/next/admin-login",
}


def _redirect_to(target: str) -> Callable[[Request], RedirectResponse]:
    def go(request: Request) -> RedirectResponse:
        query = request.url.query
        return RedirectResponse(target + (f"?{query}" if query else ""), status_code=307)

    return go


MAX_REQUEST_BYTES = MAX_BYTES + 1024 * 1024  # the largest photo plus room for the form around it
API_PREFIX = "/api/v1"  # change this, never the individual routes, when the API gets a version 2


def create_app() -> FastAPI:
    """Build the app from the settings."""
    settings = get_settings()
    check_production_settings(settings)
    configure_logging(settings.log_level, settings.log_json)
    app = FastAPI(title="AdBanao", version="0.1.0", lifespan=lifespan)
    # Added first, so it sits inside RequestIdMiddleware and its 413 answers carry the request id.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=MAX_REQUEST_BYTES)
    web = Path(settings.web_dir) if settings.web_dir else ENV_FILE.parent / "web" / "dist"
    production = settings.app_env == "production"
    dev_origins = None if production else r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"
    # Inside the security headers, so a 403 from the CSRF check carries them too (P2-12).
    app.add_middleware(
        CsrfMiddleware,
        config=CsrfConfig(
            session_cookie=SESSION_COOKIE,
            allowed_origins=(settings.frontend_origin,),
            origin_regex=dev_origins,
            secure=production,
            domain=settings.cookie_domain,
            protected_prefix=API_PREFIX,
        ),
    )
    app.add_middleware(
        SecurityHeadersMiddleware,
        csp=app_csp(web / "index.html"),
        legacy_csp=legacy_csp(),
        is_legacy_page=is_legacy_page,
        hsts=production,  # development runs on plain http
    )
    app.add_middleware(RequestIdMiddleware)
    # Text answers (scripts, styles, JSON) are compressed; images are already compressed and are left alone.
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    # CORS is added last, so it is outermost: every answer from the layers inside, errors included, carries the CORS
    # headers the page needs to read it. Preflight answers come from CORS itself and so carry no request id.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        # Dev convenience: the page may be opened as localhost or 127.0.0.1 on any port.
        allow_origin_regex=dev_origins,
        allow_credentials=True,  # the sign-in cookie
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[REQUEST_ID_HEADER],  # so the page can show the id when something fails
    )
    install_error_handlers(app)
    app.include_router(
        health.router, responses=ERROR_RESPONSES
    )  # /health stays at the root: hosting services and monitors probe it
    for router in (
        auth.router,
        account.router,
        notifications.router,
        reports.router,
        admin.router,
        brands.router,
        products.router,
        ads.router,
    ):
        app.include_router(router, prefix=API_PREFIX, responses=ERROR_RESPONSES)
    if settings.app_env == "test":
        app.include_router(testing.router)  # before the page mounts below, which would answer every other path
    if (web / "index.html").is_file():
        for old, new in LEGACY_PAGE_REDIRECTS.items():
            app.add_api_route(old, _redirect_to(new), methods=["GET", "HEAD"], include_in_schema=False)
        app.mount("/next", SPAStaticFiles(directory=web, html=True), name="web")
    pages = Path(settings.frontend_dir) if settings.frontend_dir else ENV_FILE.parent / "frontend"
    if pages.is_dir():
        # Last, so every API route above wins. Unknown API paths still answer with the JSON error body.
        app.mount("/", StaticFiles(directory=pages, html=True), name="pages")
    return app


app = create_app()
