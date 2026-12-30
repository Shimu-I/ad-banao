"""The API routes win, unknown paths get the standard error body, and no repository files are served."""

import pytest
from fastapi.testclient import TestClient

from tests.support.plugin import make_app

app = make_app()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.mark.tc("IT-WEB-001")
def test_api_routes_still_win_over_the_pages(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/v1/users/me").status_code == 401


@pytest.mark.tc("API-BASE-002")
def test_an_unknown_path_still_gets_the_standard_error_body(client):
    r = client.get("/api/v1/does-not-exist")
    assert r.status_code == 404
    body = r.json()
    assert body["error"]["code"]
    assert body["error"]["request_id"] == r.headers["X-Request-ID"]


@pytest.mark.tc("IT-WEB-001")
def test_other_files_in_the_repository_are_not_served(client):
    for path in ["/../.env", "/%2e%2e/.env", "/../backend/app/main.py"]:
        assert client.get(path).status_code in (400, 404)
