"""The app factory: builds a FastAPI app from settings, with its middleware, routers, pages and per-app resources.

Importing this module has no side effects. `create_app(settings)` returns a new app; its lifespan builds the
database engine, session factory, file storage and AI providers and keeps them on `app.state`, where request
dependencies (app/api/v1/deps.py, app/db/session.py) read them. Tests pass their own `AppResources` instead, so
every app in a test run shares one engine (an in-memory SQLite database lives on a single connection).
`app/main.py` is the only module that builds an app at import time: it is the ASGI entry.
"""

import logging
import mimetypes
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from http import HTTPStatus
from pathlib import Path
from threading import Thread

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import Receive, Scope, Send

from app.ai.playbook.loader import load_playbook
from app.api.registry import API_PREFIX, include_routers
from app.api.v1.deps import SESSION_COOKIE
from app.bootstrap_admin import ensure_admin
from app.core.config import ENV_FILE, Settings, check_production_settings
from app.core.error_reporting import start_error_reporting
from app.core.errors import install_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import (
    BodySizeLimitMiddleware,
    CsrfConfig,
    CsrfMiddleware,
    RequestIdMiddleware,
    SecurityHeadersMiddleware,
)
from app.core.request_context import REQUEST_ID_HEADER
from app.core.security_policy import app_csp
from app.db import models  # noqa: F401  (importing registers the tables on Base)
from app.db.session import Base
from app.demo import seed_demo
from app.domain.images import MAX_BYTES
from app.domain.jobs import SystemJobKind
from app.jobs.worker import JobWorker
from app.providers.model_lists import log_missing_models
from app.rendering.render import shapes_complex_text
from app.resources import AppResources, build_resources
from app.services.ad_jobs import ad_job_handler
from app.services.file_cleanup import FileCleanup, with_file_cleanup
from app.services.library_fill import LibraryFill, with_library_fill
from app.services.opinions import OpinionService, with_opinions
from app.services.uow import UnitOfWork
from app.services.variants import VariantDiscard, VariantService, with_variant_discard, with_variants

log = logging.getLogger(__name__)


def attach_resources(app: FastAPI, resources: AppResources) -> None:
    """Keep the resources on app.state, where the request dependencies look for them."""
    app.state.resources = resources


def _prepare_database(resources: AppResources) -> None:
    """Start-up work: tables outside production, demo data and the bootstrap admin when configured."""
    settings = resources.settings
    # Development and tests build tables directly. Production uses `alembic upgrade head`.
    if settings.app.env != "production":
        Base.metadata.create_all(bind=resources.engine)
    if settings.app.seed_demo:
        with resources.sessionmaker() as db:
            seed_demo(db)
    if settings.auth.admin_bootstrap_email:
        with resources.sessionmaker() as db:
            ensure_admin(
                db,
                settings.auth.admin_bootstrap_email,
                settings.auth.admin_bootstrap_password,
                settings.auth.admin_bootstrap_secret_word,
            )


def _log_text_shaping(settings: Settings) -> None:
    """Say at start-up whether Bangla can be drawn correctly on this machine; an error in production."""
    if shapes_complex_text():
        log.info("text shaping: Raqm is available")
    else:
        level = logging.ERROR if settings.app.env == "production" else logging.WARNING
        log.log(level, "text shaping: Raqm is missing, so Bangla letters would not be joined correctly")


def _start_model_check(settings: Settings) -> None:
    """Compare the AI models with what the services offer, in the background: the start never waits for it."""
    if settings.ai.model_check:
        Thread(target=log_missing_models, args=(settings,), name="model-check", daemon=True).start()


def job_worker(resources: AppResources) -> JobWorker:
    """The worker for the jobs of people and the app's own daily ones; it is not started."""

    def units() -> UnitOfWork:
        return UnitOfWork(resources.sessionmaker)

    sessions, storage, settings = resources.sessionmaker, resources.storage, resources.settings
    ads = ad_job_handler(sessions, storage, resources.providers, settings)
    people = with_variants(sessions, lambda units: VariantService(units, storage, resources.ai_router, settings), ads)
    people = with_opinions(sessions, lambda units: OpinionService(units, storage, resources.ai_router), people)
    cleanup = FileCleanup(units, storage)
    fill = LibraryFill(units, storage, resources.ai_router, settings)
    own = with_variant_discard(VariantDiscard(units), with_library_fill(fill, people))
    handler = with_file_cleanup(cleanup, own, delete=settings.storage.gc_delete)
    # The discard comes first, so that the clean-up of the files counts what it marked.
    daily = [
        SystemJobKind.VARIANTS_DISCARD,
        SystemJobKind.FILES_GC,
        *([SystemJobKind.LIBRARY_FILL] if fill.switched_on else []),
    ]
    return JobWorker(sessions, handler, daily=daily)


def _start_job_worker(resources: AppResources) -> JobWorker | None:
    """Start the thread that runs queued jobs; None on SQLite or when switched off, where jobs run in the request."""
    if resources.engine.dialect.name != "postgresql" or not resources.settings.app.job_worker:
        return None
    worker = job_worker(resources)
    worker.start()
    return worker


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Build the app's resources unless they were given, prepare the database, and release the engine at shutdown.

    The job worker runs in between; at shutdown it finishes the job it is on first.

    A mistake in the playbook stops the start here, not a seller's ad later.

    Resources that were passed to create_app belong to the caller, who disposes of their engine.
    """
    load_playbook()
    owned = not hasattr(app.state, "resources")
    if owned:
        attach_resources(app, build_resources(app.state.settings))
    resources: AppResources = app.state.resources
    _prepare_database(resources)
    _log_text_shaping(resources.settings)
    _start_model_check(resources.settings)
    worker = app.state.job_worker = _start_job_worker(resources)
    try:
        yield
    finally:
        if worker is not None:
            app.state.job_worker = None
            await run_in_threadpool(worker.stop)
        if owned:
            resources.engine.dispose()


mimetypes.add_type("application/manifest+json", ".webmanifest")  # Python does not know the type


# Big files of the cutout (ADR 0055) and of the reader (ADR 0060). The web build puts a compressed copy (.gz) next to
# each: compressing 15 MB for each download would keep a small server busy for seconds.
COMPRESSED_BY_THE_BUILD = {
    ".wasm": "application/wasm",
    ".onnx": "application/octet-stream",
    ".traineddata": "application/octet-stream",
}


class SPAStaticFiles(StaticFiles):
    """Serves the built React app.

    A path with no file (a page route such as /profile) gets index.html, so the app's router can handle it.
    A missing asset (a path with a file extension) is still a real 404.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        """Serve the file, or index.html for a page route without a file so the app's router can handle it."""
        kind = COMPRESSED_BY_THE_BUILD.get(Path(path).suffix)
        if kind and "gzip" in Headers(scope=scope).get("accept-encoding", ""):
            with suppress(StarletteHTTPException):  # not every build has the compressed copy
                ready = await super().get_response(f"{path}.gz", scope)
                ready.headers.update({"Content-Type": kind, "Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
                return _page_headers(ready, path)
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


def _moved_from_next(request: Request) -> RedirectResponse:
    """Lead /next/<page> to /<page>: bookmarks and emailed links from when the app was served under /next/ still work.

    The slashes at the start are dropped, because a browser reads "//evil.example" as another site.
    """
    path = request.url.path.removeprefix("/next").lstrip("/")
    query = request.url.query
    return RedirectResponse(f"/{path}" + (f"?{query}" if query else ""), status_code=HTTPStatus.PERMANENT_REDIRECT)


# Addresses of the server itself: one that does not exist is an error there, never a page. /test holds the routes that
# exist only with APP_ENV=test.
SERVER_PREFIXES = ("/api/", "/health/", "/test/")


def _serve_pages(app: FastAPI, web: Path) -> None:
    """Answer every address that no route has with the React app; the server's own addresses keep their errors.

    This is the router's last resort rather than a mount at "/": a mount matches every path, so a wrong method on an
    API route would get a page instead of 405.
    """
    for old in ("/next", "/next/{page:path}"):
        app.add_api_route(old, _moved_from_next, methods=["GET", "HEAD"], include_in_schema=False)
    pages = SPAStaticFiles(directory=web, html=True)
    not_found = app.router.default

    async def page_or_not_found(scope: Scope, receive: Receive, send: Send) -> None:
        page = scope["type"] == "http" and scope["method"] in ("GET", "HEAD")
        if page and not scope["path"].startswith(SERVER_PREFIXES):
            await pages(scope, receive, send)
        else:
            await not_found(scope, receive, send)

    app.router.default = page_or_not_found


MAX_REQUEST_BYTES = MAX_BYTES + 1024 * 1024  # the largest photo plus room for the form around it


def create_app(settings: Settings, resources: AppResources | None = None) -> FastAPI:
    """Build a new app from settings.

    Args:
        settings: The configuration of this app; kept on app.state.settings.
        resources: Ready-made resources (tests). When None, the lifespan builds them from settings at start-up.

    Returns:
        The app, with middleware, error handlers, routers and, when the React app is built, the pages.
    """
    check_production_settings(settings)
    configure_logging(settings.app.log_level, settings.app.log_json)
    start_error_reporting(settings)
    app = FastAPI(title="AdBanao", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.job_worker = None  # the lifespan starts it
    if resources is not None:
        attach_resources(app, resources)
    # Added first, so it sits inside RequestIdMiddleware and its 413 answers carry the request id.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=MAX_REQUEST_BYTES)
    web = Path(settings.app.web_dir) if settings.app.web_dir else ENV_FILE.parent / "web" / "dist"
    production = settings.app.env == "production"
    dev_origins = None if production else r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"
    # Inside the security headers, so a 403 from the CSRF check carries them too (P2-12).
    app.add_middleware(
        CsrfMiddleware,
        config=CsrfConfig(
            session_cookie=SESSION_COOKIE,
            allowed_origins=(settings.app.frontend_origin,),
            origin_regex=dev_origins,
            secure=production,
            domain=settings.auth.cookie_domain,
            protected_prefix=API_PREFIX,
        ),
    )
    app.add_middleware(
        SecurityHeadersMiddleware,
        csp=app_csp(web / "index.html", settings.storage.image_origin),
        hsts=production,  # development runs on plain http
    )
    app.add_middleware(RequestIdMiddleware)
    # Text answers (scripts, styles, JSON) are compressed; images are already compressed and are left alone.
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    # CORS is added last, so it is outermost: every answer from the layers inside, errors included, carries the CORS
    # headers the page needs to read it. Preflight answers come from CORS itself and so carry no request id.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.app.frontend_origin],
        # Dev convenience: the page may be opened as localhost or 127.0.0.1 on any port.
        allow_origin_regex=dev_origins,
        allow_credentials=True,  # the sign-in cookie
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[REQUEST_ID_HEADER],  # so the page can show the id when something fails
    )
    install_error_handlers(app)
    include_routers(app, settings)
    if (web / "index.html").is_file():
        _serve_pages(app, web)
    return app
