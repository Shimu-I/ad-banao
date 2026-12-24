"""Health checks probed by the host and monitors: the API, the database and the configured AI providers."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.deps import AiProviders, RequestSettings
from app.db.session import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health(settings: RequestSettings) -> dict[str, Any]:
    """Report that the API is up and which environment it runs in."""
    return {"status": "ok", "environment": settings.app_env}


@router.get("/health/db")
def health_db(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Report whether the database answers; 503 without connection details when it does not."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        # Do not leak connection details to the client.
        raise HTTPException(status_code=503, detail="Database unavailable") from None
    return {"status": "ok"}


@router.get("/health/providers")
def health_providers(found: AiProviders) -> dict[str, Any]:
    """Which AI services are set up. Nothing is called and no key is shown."""
    return {
        "configured": [{"name": p.name, "model": getattr(p, "model", "")} for p in found],
        "fallback": "basic",  # without a working provider the text comes from the built-in template
    }
