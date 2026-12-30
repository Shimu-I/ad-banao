"""Schemathesis fuzzing of every operation, signed in as a verified admin (API-FUZZ-001),
and the OpenAPI links from a created thing to its own routes (API-FUZZ-002).

Runs in-process against the same app as the other API tests, so it needs no server and its writes are rolled back.
Every example gets a fresh admin session, because an example may sign out or end every session.
"""

from collections import Counter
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
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.v1.deps import SESSION_COOKIE
from app.core.middleware import CSRF_COOKIE, CSRF_HEADER
from app.db.models import Brand, Product, User, UserSession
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
def signed_in(db_session: Session, admin: httpx.Client) -> Callable[[], dict[str, dict[str, str]]]:
    """Make the cookies and the CSRF header of a new admin-verified session for each example.

    Without the header every POST, PATCH and DELETE stops at the CSRF check, and the run says nothing about them.
    """
    admin_id = db_session.scalar(select(User.id).where(User.email == ADMIN_EMAIL))

    def make() -> dict[str, dict[str, str]]:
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
        return {"cookies": {SESSION_COOKIE: token, CSRF_COOKIE: "fuzz"}, "headers": {CSRF_HEADER: "fuzz"}}

    return make


@pytest.mark.fuzz
@pytest.mark.tc("API-FUZZ-001")
@schema.parametrize()
@settings(max_examples=EXAMPLES, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_every_operation_answers_as_documented(
    case: schemathesis.Case, signed_in: Callable[[], dict[str, dict[str, str]]], mail_sink: object
):
    # mail_sink turns email on, so the email routes answer instead of 503 "not set up"
    case.call_and_validate(**signed_in(), checks=CHECKS)


@pytest.mark.fuzz
@pytest.mark.tc("API-FUZZ-002")
@pytest.mark.parametrize("thing", ["brand", "product"])
def test_created_things_can_be_read_and_changed_through_their_links(
    api_app: FastAPI,
    db_session: Session,
    admin: httpx.Client,
    signed_in: Callable[[], dict[str, dict[str, str]]],
    thing: str,
):
    chained = [f"create_{thing}", f"get_{thing}", f"update_{thing}"]
    linked = schemathesis.openapi.from_asgi("/openapi.json", api_app).include(operation_id=chained)
    answers: Counter[tuple[str, int]] = Counter()

    class Chain(linked.as_state_machine()):  # type: ignore[misc]
        def setup(self) -> None:
            # Every scenario starts without rows, else a name taken by the last one changes the answer (409).
            for model in (Product, Brand):
                db_session.execute(delete(model))
            db_session.commit()
            self.brand_id = admin.post("/api/v1/brands", json={"name": "Linked"}).json()["id"]

        def before_call(self, case: schemathesis.Case) -> None:
            if case.operation.path == "/api/v1/products" and isinstance(case.body, dict):
                case.body["brand_id"] = self.brand_id  # with a random one no product is ever created

        def get_call_kwargs(self, case: schemathesis.Case) -> dict[str, dict[str, str]]:
            return signed_in()

        def after_call(self, response: schemathesis.Response, case: schemathesis.Case) -> None:
            answers[case.operation.definition.raw["operationId"], response.status_code] += 1

        def validate_response(self, response: schemathesis.Response, case: schemathesis.Case, **kwargs: object) -> None:
            case.validate_response(response, checks=CHECKS)

    Chain.run(settings=settings(max_examples=EXAMPLES, deadline=None, suppress_health_check=list(HealthCheck)))

    # The links were really followed to the new row, not only tried.
    assert answers[f"create_{thing}", 201], answers
    assert answers[f"get_{thing}", 200], answers
    assert answers[f"update_{thing}", 200], answers
