"""Request ids, one error format, readable logs and AI settings (goal F8)."""

import json
import logging

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("httpx")

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.logging import JsonFormatter, RequestIdFilter
from app.core.request_context import clean_request_id, request_id_var
from app.providers.llm import GeminiProvider, GroqProvider, providers_from_settings
from tests.support.plugin import make_app, use_ai_providers

app = make_app()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.mark.tc("API-BASE-001")
def test_every_answer_has_a_request_id(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert len(r.headers["X-Request-ID"]) >= 8


@pytest.mark.tc("API-BASE-001")
def test_a_safe_id_from_the_caller_is_kept_and_an_unsafe_one_replaced(client):
    assert (
        client.get("/health", headers={"X-Request-ID": "trace-abc-12345"}).headers["X-Request-ID"] == "trace-abc-12345"
    )
    bad = client.get("/health", headers={"X-Request-ID": "x y\\n<script>"}).headers["X-Request-ID"]
    assert bad != "x y\\n<script>"
    assert clean_request_id(bad) == bad


@pytest.mark.tc("API-BASE-002")
def test_not_found_uses_the_error_format(client):
    r = client.get("/nope")
    body = r.json()
    assert r.status_code == 404
    assert body["error"]["code"] == "not_found"
    assert body["error"]["message"]
    assert body["error"]["request_id"] == r.headers["X-Request-ID"]


@pytest.mark.tc("API-BASE-002")
def test_signed_out_and_conflict_keep_their_detail_and_get_a_code(client):
    r = client.get("/api/v1/users/me")
    assert r.status_code == 401
    assert r.json()["error"]["message"] == "Not signed in"
    assert r.json()["error"]["code"] == "not_signed_in"
    user = {"email": "found1@example.com", "password": "Correct-horse-9", "display_name": "Found"}
    assert client.post("/api/v1/auth/signup", json=user).status_code == 201
    dup = client.post("/api/v1/auth/signup", json=user)
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "conflict"
    assert "already exists" in dup.json()["error"]["message"]


@pytest.mark.tc("API-BASE-002")
def test_validation_errors_are_listed_with_a_code(client):
    r = client.post("/api/v1/auth/signup", json={"email": "not-an-email"})
    body = r.json()
    assert r.status_code == 422
    assert body["error"]["code"] == "validation_error"
    assert isinstance(body["error"]["details"], list)
    assert body["error"]["request_id"] == r.headers["X-Request-ID"]


def _app_with_test_routes():
    test_app = make_app()

    @test_app.get("/_named")
    def named():
        raise HTTPException(status_code=422, detail={"code": "not_an_image", "message": "x"})

    @test_app.get("/_boom")
    def boom():
        raise RuntimeError("secret internal detail")

    # The pages are mounted at "/" and match everything, so routes added later must go in front of them.
    added = [r for r in test_app.router.routes if getattr(r, "path", "") in ("/_named", "/_boom")]
    for route in added:
        test_app.router.routes.remove(route)
    test_app.router.routes[0:0] = added
    return test_app


@pytest.mark.tc("API-BASE-002")
def test_a_route_that_names_its_problem_keeps_that_code():
    with TestClient(_app_with_test_routes()) as c:
        r = c.get("/_named")
    assert r.json()["error"]["code"] == "not_an_image"
    assert r.json()["error"]["message"] == "x"


@pytest.mark.tc("SEC-ERR-001")
def test_unexpected_error_hides_the_cause_and_is_logged_with_the_id(caplog, monkeypatch):
    test_app = _app_with_test_routes()  # building the app sets up our logger, so change it afterwards
    monkeypatch.setattr(logging.getLogger("app"), "propagate", True)  # let caplog see our logger
    with TestClient(test_app, raise_server_exceptions=False) as c, caplog.at_level(logging.ERROR, logger="app.errors"):
        r = c.get("/_boom")
    body = r.json()
    assert r.status_code == 500
    assert body["error"]["code"] == "internal_error"
    assert "secret internal detail" not in r.text
    assert r.headers["X-Request-ID"] == body["error"]["request_id"]
    assert any("unhandled error" in rec.getMessage() for rec in caplog.records)


@pytest.mark.tc("API-BASE-003")
def test_json_log_line_is_valid_json_with_the_request_id():
    token = request_id_var.set("req-123456")
    try:
        record = logging.LogRecord("app.access", logging.INFO, "f", 1, "GET %s -> %s", ("/health", 200), None)
        record.status = 200
        RequestIdFilter().filter(record)
        data = json.loads(JsonFormatter().format(record))
    finally:
        request_id_var.reset(token)
    assert data["request_id"] == "req-123456"
    assert data["status"] == 200
    assert data["message"] == "GET /health -> 200"


class _Settings:
    def __init__(self, gemini="", groq=""):
        self.gemini_api_key, self.groq_api_key = gemini, groq
        self.gemini_model, self.groq_model = "gemini-test-model", "groq-test-model"


@pytest.mark.tc("UT-GEN-015")
def test_model_names_come_from_settings():
    found = providers_from_settings(_Settings("g-key", "q-key"))
    assert [type(p) for p in found] == [GeminiProvider, GroqProvider]
    assert [p.model for p in found] == ["gemini-test-model", "groq-test-model"]
    assert providers_from_settings(_Settings()) == []


@pytest.mark.tc("API-HEALTH-002")
def test_provider_health_lists_models_but_never_keys(client, monkeypatch):
    use_ai_providers(app, monkeypatch, providers_from_settings(_Settings("SECRET-GEMINI-KEY")))
    r = client.get("/health/providers")
    assert r.status_code == 200
    assert r.json()["configured"] == [{"name": "gemini", "model": "gemini-test-model"}]
    assert "SECRET-GEMINI-KEY" not in r.text
