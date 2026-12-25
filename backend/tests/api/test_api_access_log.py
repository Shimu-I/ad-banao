"""The access log line: route, status, duration, request id and user, and no personal data (P2-13)."""

import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.core.logging import JsonFormatter, RequestIdFilter
from app.db.models import User


class _Lines(logging.Handler):
    """Keeps every record the way production writes it."""

    def __init__(self):
        super().__init__()
        self.addFilter(RequestIdFilter())
        self.setFormatter(JsonFormatter())
        self.texts = []

    def emit(self, record):
        self.texts.append(self.format(record))

    def last(self, logger):
        return [line for line in map(json.loads, self.texts) if line["logger"] == logger][-1]


@pytest.fixture
def lines(api_app):
    handler = _Lines()
    logger = logging.getLogger("app")
    logger.addHandler(handler)
    yield handler
    logger.removeHandler(handler)


@pytest.mark.tc("SEC-LOG-001")
def test_a_signed_in_request_logs_route_status_duration_request_and_user(user_a, lines):
    client = user_a.client
    me = client.get("/api/v1/users/me").json()

    response = client.get("/api/v1/ads/987654", params={"q": "private-words"})

    line = lines.last("app.access")
    assert line["method"] == "GET"
    assert line["route"] == "/api/v1/ads/{ad_id}"
    assert line["path"] == "/api/v1/ads/987654"
    assert line["status"] == 404
    assert line["duration_ms"] >= 0
    assert line["request_id"] == response.headers["X-Request-ID"]
    assert line["user_id"] == me["id"]
    assert f"user {me['id']}" in line["message"]  # the plain text format shows only the message
    text = "\n".join(lines.texts)
    assert "private-words" not in text
    assert me["email"] not in text


@pytest.mark.tc("SEC-LOG-001")
def test_the_access_line_also_names_the_person_by_public_id(user_a, lines, db_session):
    user_a.client.get("/api/v1/users/me")

    line = lines.last("app.access")
    assert line["user_public_id"] == str(db_session.get(User, line["user_id"]).public_id)


@pytest.mark.tc("SEC-LOG-001")
@pytest.mark.parametrize(("path", "route"), [("/health", "/health"), ("/no-such-page", None)])
def test_a_signed_out_request_has_no_user_and_an_unknown_path_no_route(anonymous, api_app, lines, path, route):
    TestClient(api_app).get(path)

    line = lines.last("app.access")
    assert line["route"] == route
    assert line["user_id"] is None


@pytest.mark.tc("REG-027", "SEC-ERR-001")
def test_the_log_line_of_an_unexpected_error_carries_the_request_id(api_app, lines, monkeypatch):
    def boom(self):
        raise RuntimeError("broken on purpose")

    monkeypatch.setattr("app.repositories.health.HealthRepository.ping", boom)

    response = TestClient(api_app, raise_server_exceptions=False).get("/health/db")

    assert response.status_code == 500
    assert lines.last("app.errors")["request_id"] == response.json()["error"]["request_id"]
