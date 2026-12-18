"""API suite (docs/testing/api.md; P1-14): clients for the fixture users, and OpenAPI validation of every response.

In-process by default: each client is a TestClient of one app whose requests share `db_session`, so everything a test
writes is rolled back. With `--base-url https://...` the suite runs against a running server instead, and only tests
marked `readonly` run (the others would write data there).

Every response to an /api/ or /health request is checked against the app's OpenAPI schema: its status code must be
documented for that operation, and its body and content type must match (Schemathesis). A mismatch fails the test.
"""

from __future__ import annotations

import contextlib
import io
import itertools
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import httpx
import pytest
import schemathesis
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

PASSWORD = "blue-River-42"
ADMIN_EMAIL = "boss@example.com"  # an admin by ADMIN_EMAILS in backend/tests/conftest.py
ADMIN_SECRET = "boss-secret-1"
VALIDATED_PREFIXES = ("/api/", "/health")
_numbers = itertools.count(1)


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register --base-url (the Selenium suite has an option of the same name; one of them is enough)."""
    with contextlib.suppress(ValueError):
        parser.addoption("--base-url", default=None, help="run the read-only API tests against this server")


def _base_url(config: pytest.Config) -> str | None:
    value = config.getoption("--base-url", default=None)
    return str(value).rstrip("/") if value else None


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Against a live server: run only `readonly` tests, and let them use the network."""
    if not _base_url(config):
        return
    writes = pytest.mark.skip(reason="writes data; runs in-process only (not with --base-url)")
    for item in items:
        if "/api/" not in item.nodeid:
            continue
        if item.get_closest_marker("readonly") is None:
            item.add_marker(writes)
        else:
            item.add_marker(pytest.mark.enable_socket)


@pytest.fixture
def base_url(request: pytest.FixtureRequest) -> str | None:
    """The live server, or None in-process."""
    return _base_url(request.config)


@pytest.fixture
def api_app(db_session: Session) -> FastAPI:
    """One app per test whose requests use db_session (rolled back afterwards)."""
    from app.db.session import get_db
    from app.main import create_app

    app = create_app()

    def shared_session() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = shared_session
    # The real lifespan's create_all borrows the one shared in-memory SQLite connection and, returning it to the
    # pool, rolls back db_session's outer transaction (REG-010). Schemathesis starts the lifespan of the app it
    # calls, so this app gets none; db_session already made the tables.
    app.router.lifespan_context = _no_lifespan
    return app


@asynccontextmanager
async def _no_lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield


@pytest.fixture
def openapi(api_app: FastAPI, base_url: str | None) -> Any:
    """The OpenAPI schema the responses are checked against (the live server's own with --base-url)."""
    if base_url:
        return schemathesis.openapi.from_url(f"{base_url}/openapi.json")
    return schemathesis.openapi.from_dict(api_app.openapi())


def check_response(schema: Any, response: httpx.Response) -> None:
    """Fail unless the response's status is documented for its operation and its body and type match."""
    path = response.request.url.path
    if not path.startswith(VALIDATED_PREFIXES):
        return
    method = response.request.method
    response.read()
    operation = schema.find_operation_by_path(method, path)
    if operation is None:
        raise AssertionError(f"{method} {path} is not in the OpenAPI schema")
    documented = set(operation.definition.raw.get("responses", {}))
    status = str(response.status_code)
    if status not in documented and "default" not in documented:
        raise AssertionError(
            f"{method} {path} answered {status}, which its OpenAPI operation does not document "
            f"(documented: {', '.join(sorted(documented))}); body: {response.text[:300]}"
        )
    operation.validate_response(response)


def _client(app: FastAPI, schema: Any, base_url: str | None) -> httpx.Client:
    def validate(response: httpx.Response) -> None:
        check_response(schema, response)

    client: httpx.Client = httpx.Client(base_url=base_url, timeout=60) if base_url else TestClient(app)
    client.event_hooks["response"] = [validate]
    return client


@pytest.fixture
def new_client(api_app: FastAPI, openapi: Any, base_url: str | None) -> Iterator[Callable[[], httpx.Client]]:
    """Make more validated clients (each with its own cookies)."""
    made: list[httpx.Client] = []

    def make() -> httpx.Client:
        client = _client(api_app, openapi, base_url)
        made.append(client)
        return client

    yield make
    for client in made:
        client.close()


@pytest.fixture
def anonymous(new_client: Callable[[], httpx.Client]) -> httpx.Client:
    """A client that has not signed in."""
    return new_client()


def unique_email(name: str) -> str:
    """A fresh address on the reserved test domain."""
    return f"{name}+{next(_numbers)}@example.test"


def photo_bytes(
    size: tuple[int, int] = (800, 800), image_format: str = "JPEG", color: tuple[int, ...] = (30, 120, 70)
) -> bytes:
    """A plain test photo."""
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, image_format)
    return buffer.getvalue()


@dataclass
class Seller:
    """A signed-up, verified user with one brand and one product (with photo)."""

    client: httpx.Client
    email: str
    user: dict[str, Any]
    brand: dict[str, Any]
    product: dict[str, Any]


def sign_up(client: httpx.Client, email: str, display_name: str = "Seller") -> dict[str, Any]:
    """Sign up through the API; the client keeps the session cookie."""
    response = client.post(
        "/api/v1/auth/signup", json={"email": email, "password": PASSWORD, "display_name": display_name}
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def make_seller(client: httpx.Client, name: str, *, photo: bool = True) -> Seller:
    """A user with a brand and a product (285 BDT) with an 800x800 photo."""
    email = unique_email(name)
    user = sign_up(client, email, name.capitalize())
    brand = client.post("/api/v1/brands", json={"name": f"{name.capitalize()} Store"})
    assert brand.status_code == 201, brand.text
    product = client.post(
        "/api/v1/products",
        json={"brand_id": brand.json()["id"], "name": "Mustard Oil", "price": "285", "unit": "500ml",
              "key_features": ["Cold pressed", "No added colour"]},
    )  # fmt: skip
    assert product.status_code == 201, product.text
    if photo:
        upload = client.post(
            f"/api/v1/products/{product.json()['id']}/image", files={"file": ("p.jpg", photo_bytes(), "image/jpeg")}
        )
        assert upload.status_code == 200, upload.text
    return Seller(client, email, user, brand.json(), product.json())


@pytest.fixture
def no_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    """No AI providers: copy falls back to basic text."""
    monkeypatch.setattr("app.api.v1.ads.providers_from_settings", lambda settings: [])
    monkeypatch.setattr("app.api.v1.products.providers_from_settings", lambda settings: [])


@pytest.fixture
def user_a(new_client: Callable[[], httpx.Client], no_ai: None) -> Seller:
    """Verified user A with one brand and one product with a photo."""
    return make_seller(new_client(), "asha")


@pytest.fixture
def user_b(new_client: Callable[[], httpx.Client], no_ai: None) -> Seller:
    """Verified user B, same shape as A."""
    return make_seller(new_client(), "bilal")


@pytest.fixture
def admin(new_client: Callable[[], httpx.Client]) -> httpx.Client:
    """An admin signed in on the admin page with the secret word (admin-verified session)."""
    client = new_client()
    sign_up(client, ADMIN_EMAIL, "Boss")
    response = client.post(
        "/api/v1/auth/admin-login", json={"email": ADMIN_EMAIL, "password": PASSWORD, "secret_word": ADMIN_SECRET}
    )
    assert response.status_code == 200, response.text
    return client
