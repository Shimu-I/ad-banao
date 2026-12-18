"""The API also serves the pages, so online the page and the API share one address."""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize("path", ["/", "/index.html", "/admin-login.html", "/dashboard.html"])
def test_pages_are_served(client, path):
    r = client.get(path)
    assert r.status_code == 200
    assert "<html" in r.text.lower()


def test_static_scripts_are_served(client):
    assert client.get("/auth/auth.js").status_code == 200


def test_api_routes_still_win_over_the_pages(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/v1/users/me").status_code == 401


def test_an_unknown_path_still_gets_the_standard_error_body(client):
    r = client.get("/api/v1/does-not-exist")
    assert r.status_code == 404
    body = r.json()
    assert body["code"]
    assert body["request_id"] == r.headers["X-Request-ID"]


def test_other_files_in_the_repository_are_not_served(client):
    for path in ["/../.env", "/%2e%2e/.env", "/../backend/app/main.py"]:
        assert client.get(path).status_code in (400, 404)
