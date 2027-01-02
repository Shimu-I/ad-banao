"""Every error answers `{error: {code, message, details, request_id, words}}` (docs/testing/api.md, from P2-14)."""

import pytest
from fastapi.testclient import TestClient

from app.core.middleware import CSRF_COOKIE
from app.factory import MAX_REQUEST_BYTES

BRANDS = "/api/v1/brands"


def _error(response, status):
    """The error of a response that has the envelope and nothing beside it."""
    assert response.status_code == status, response.text
    assert set(response.json()) == {"error"}
    error = response.json()["error"]
    assert set(error) == {"code", "message", "details", "request_id", "words"}
    assert isinstance(error["message"], str)
    assert error["message"]
    assert error["request_id"] == response.headers["x-request-id"]
    return error


@pytest.mark.tc("SEC-ERR-001")
@pytest.mark.parametrize(
    ("method", "path", "status", "code"),
    [
        ("GET", "/api/v1/users/me", 401, "not_signed_in"),
        ("GET", "/api/v1/no-such-route", 404, "not_found"),
        ("DELETE", "/health", 405, "method_not_allowed"),
    ],
)
def test_refusals_and_unknown_addresses(api_app, method, path, status, code):
    error = _error(TestClient(api_app).request(method, path), status)

    assert error["code"] == code
    assert error["details"] is None


@pytest.mark.tc("SEC-ERR-001")
def test_an_invalid_body_lists_the_fields(user_a):
    error = _error(user_a.client.post(BRANDS, json={"name": 5}), 422)

    assert error["code"] == "validation_error"
    assert [problem["loc"] for problem in error["details"]] == [["body", "name"]]


@pytest.mark.tc("SEC-ERR-001")
def test_a_named_problem_keeps_its_code_and_details(user_a):
    product = user_a.client.post("/api/v1/products", json={"brand_id": user_a.brand["id"], "name": "No price"}).json()

    error = _error(user_a.client.post(f"/api/v1/products/{product['id']}/ads", json={}), 422)

    assert {"missing_price", "missing_image"} <= {issue["code"] for issue in error["details"]["issues"]}


@pytest.mark.tc("SEC-ERR-001")
def test_answers_written_by_the_middleware(user_a):
    too_large = user_a.client.post(BRANDS, content=b"x", headers={"content-length": str(MAX_REQUEST_BYTES + 1)})
    forged = user_a.client.post(BRANDS, json={"name": "x"}, headers={"X-CSRF-Token": "wrong"})

    assert CSRF_COOKIE in user_a.client.cookies
    assert _error(too_large, 413)["code"] == "too_large"
    assert _error(forged, 403)["code"] == "csrf_failed"


@pytest.mark.tc("SEC-ERR-001")
def test_an_unexpected_error(api_app, monkeypatch):
    def boom(self):
        raise RuntimeError("private")

    monkeypatch.setattr("app.repositories.health.HealthRepository.ping", boom)

    response = TestClient(api_app, raise_server_exceptions=False).get("/health/db")

    assert _error(response, 500)["code"] == "internal_error"
    assert "private" not in response.text
