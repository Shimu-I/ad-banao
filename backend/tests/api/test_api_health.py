"""GET /health and GET /health/ready (docs/testing/api.md, API-HEALTH-001; P2-13)."""

import pytest
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.repositories.health import HealthRepository
from app.storage import StorageUnavailableError
from app.storage.local import LocalStorage

READY = "/health/ready"
SECRET = "postgresql://owner:hunter2@db.internal/adbanao"


def _database_down(self):
    raise OperationalError("SELECT 1", {}, Exception(SECRET))


def _storage_down(self):
    raise StorageUnavailableError(SECRET)


@pytest.mark.tc("API-HEALTH-001")
@pytest.mark.readonly
def test_a_signed_out_monitor_can_ask_whether_the_api_is_up_and_ready(anonymous):
    live, ready = anonymous.get("/health"), anonymous.get(READY)

    assert live.status_code == 200
    assert live.json()["status"] == "ok"
    assert ready.status_code == 200
    body = ready.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["storage"] == "ok"
    assert body["checks"]["text_shaping"] in {"ok", "missing"}


@pytest.mark.tc("API-HEALTH-001")
@pytest.mark.parametrize(
    ("patch", "name"),
    [
        ((HealthRepository, "ping", _database_down), "database"),
        ((LocalStorage, "check", _storage_down), "storage"),
    ],
)
def test_not_ready_names_the_part_that_is_down_and_nothing_else(anonymous, monkeypatch, patch, name):
    monkeypatch.setattr(*patch)

    response = anonymous.get(READY)

    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "not_ready"
    assert {part for part, state in body["error"]["details"]["checks"].items() if state == "down"} == {name}
    assert "hunter2" not in response.text
    assert anonymous.get("/health").status_code == 200  # the process itself is alive


@pytest.mark.tc("API-HEALTH-001")
def test_the_database_check_answers_503_without_connection_details(anonymous, monkeypatch):
    monkeypatch.setattr(HealthRepository, "ping", _database_down)

    response = anonymous.get("/health/db")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "unavailable"
    assert "hunter2" not in response.text


@pytest.mark.tc("API-HEALTH-001")
def test_missing_text_shaping_is_reported_but_does_not_take_the_site_down(anonymous, monkeypatch):
    monkeypatch.setattr("app.services.readiness.shapes_complex_text", lambda: False)

    response = anonymous.get(READY)

    assert response.status_code == 200
    assert response.json()["checks"]["text_shaping"] == "missing"


@pytest.mark.tc("API-HEALTH-001", "UT-RND-005")
def test_production_is_not_ready_without_text_shaping(anonymous, monkeypatch):
    monkeypatch.setattr("app.services.readiness.shapes_complex_text", lambda: False)
    monkeypatch.setattr(get_settings().app, "env", "production")

    response = anonymous.get(READY)

    assert response.status_code == 503
    states = response.json()["error"]["details"]["checks"]
    assert states == {"database": "ok", "storage": "ok", "text_shaping": "down"}
    assert anonymous.get("/health").status_code == 200
