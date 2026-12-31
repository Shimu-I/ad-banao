"""Every router the API serves and where it is mounted, so the app factory never lists routers itself."""

from fastapi import APIRouter, Depends, FastAPI

from app.api.v1 import (
    account,
    admin,
    ads,
    audiences,
    auth,
    brands,
    briefs,
    health,
    jobs,
    notifications,
    products,
    render,
    reports,
    testing,
    variants,
)
from app.api.v1.common import refuse_nul_characters
from app.core.config import Settings
from app.core.errors import ERROR_RESPONSES

API_PREFIX = "/api/v1"  # change this, never the individual routes, when the API gets a version 2

# /health stays at the root: hosting services and monitors probe it there.
ROOT_ROUTERS: tuple[APIRouter, ...] = (health.router,)
VERSIONED_ROUTERS: tuple[APIRouter, ...] = (
    auth.router,
    account.router,
    notifications.router,
    reports.router,
    admin.router,
    brands.router,
    products.router,
    audiences.router,
    briefs.router,
    variants.router,
    ads.router,
    render.router,
    jobs.router,
)


def include_routers(app: FastAPI, settings: Settings) -> None:
    """Mount every router on the app; the test-only router only when APP_ENV is test (SEC-AUTHZ-006)."""
    for router in ROOT_ROUTERS:
        app.include_router(router, responses=ERROR_RESPONSES)
    for router in VERSIONED_ROUTERS:
        app.include_router(
            router, prefix=API_PREFIX, responses=ERROR_RESPONSES, dependencies=[Depends(refuse_nul_characters)]
        )
    if settings.app.env == "test":
        app.include_router(testing.router)
