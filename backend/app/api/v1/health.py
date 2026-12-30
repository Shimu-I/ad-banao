"""Health checks probed by the host and monitors: the process, what it needs to work, and the AI providers."""

from typing import Any

from fastapi import APIRouter

from app.api.v1.deps import AiProviders, Readiness, RequestSettings
from app.domain.catalog import CopySource
from app.schemas.health import ServiceReadiness

router = APIRouter(tags=["health"])


@router.get("/health", operation_id="get_health")
def health(settings: RequestSettings) -> dict[str, Any]:
    """Report that the process is up and which environment it runs in; asks nothing else, so it is always quick."""
    return {"status": "ok", "environment": settings.app.env}


@router.get("/health/db", operation_id="get_database_health")
def health_db(readiness: Readiness) -> dict[str, Any]:
    """Report whether the database answers; 503 without connection details when it does not."""
    readiness.require_database()
    return {"status": "ok"}


@router.get("/health/ready", operation_id="get_readiness")
def health_ready(readiness: Readiness) -> ServiceReadiness:
    """Report whether the app can serve requests: database, file storage, text shaping; 503 names the part down."""
    return ServiceReadiness(checks=readiness.require_ready())


@router.get("/health/providers", operation_id="get_provider_health")
def health_providers(found: AiProviders) -> dict[str, Any]:
    """Which AI services are set up. Nothing is called and no key is shown."""
    return {
        "configured": [{"name": p.name, "model": getattr(p, "model", "")} for p in found],
        "fallback": CopySource.BASIC,  # without a working provider the text comes from the built-in template
    }
