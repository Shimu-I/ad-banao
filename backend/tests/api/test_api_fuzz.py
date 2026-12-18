"""Schemathesis fuzzing of every operation, signed in as a verified admin (API-FUZZ-001).

Runs in-process against the same app as the other API tests, so it needs no server and its writes are rolled back.
Every example gets a fresh admin session, because an example may sign out or end every session.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import schemathesis
from fastapi import FastAPI
from hypothesis import HealthCheck, settings
from schemathesis.checks import not_a_server_error
from schemathesis.specs.openapi.checks import (
    content_type_conformance,
    response_schema_conformance,
    status_code_conformance,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.deps import SESSION_COOKIE
from app.db.models import User, UserSession
from app.domain.security import hash_token, new_session_token
from tests.api.conftest import ADMIN_EMAIL

CHECKS = [not_a_server_error, status_code_conformance, content_type_conformance, response_schema_conformance]
EXAMPLES = 25  # per operation: about 70 operations stay under a minute on SQLite

schema = schemathesis.pytest.from_fixture("fuzz_schema")


@pytest.fixture
def fuzz_schema(api_app: FastAPI, admin: httpx.Client) -> object:
    """The app's own OpenAPI document, with calls sent to the app in-process (the admin exists by now)."""
    return schemathesis.openapi.from_asgi("/openapi.json", api_app)


@pytest.fixture
def admin_cookie(db_session: Session, admin: httpx.Client) -> Callable[[], dict[str, str]]:
    """Make a new admin-verified session cookie for each example."""
    admin_id = db_session.scalar(select(User.id).where(User.email == ADMIN_EMAIL))

    def make() -> dict[str, str]:
        token = new_session_token()
        db_session.add(
            UserSession(
                user_id=admin_id,
                token_hash=hash_token(token),
                expires_at=datetime.now(UTC) + timedelta(days=1),
                admin_verified=True,
            )
        )
        db_session.commit()
        return {SESSION_COOKIE: token}

    return make


@pytest.mark.fuzz
@pytest.mark.tc("API-FUZZ-001")
@schema.parametrize()
@settings(max_examples=EXAMPLES, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_every_operation_answers_as_documented(
    case: schemathesis.Case, admin_cookie: Callable[[], dict[str, str]], mail_sink: object
):
    # mail_sink turns email on, so the email routes answer instead of 503 "not set up"
    case.call_and_validate(cookies=admin_cookie(), checks=CHECKS)
