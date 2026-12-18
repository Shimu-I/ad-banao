"""scripts/ai_smoke.py: signs in, makes a brand and product, asks for AI text, fails when only basic text came back."""

import importlib.util
import json
import re
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from app.db.session import Base, engine
from app.main import app

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("ai_smoke", ROOT / "scripts" / "ai_smoke.py")
ai_smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ai_smoke)

GOOD = {
    "description": "Cold pressed mustard oil. Price ৳285.",
    "headline": "Mustard Oil",
    "tagline": "Cold pressed",
    "cta": "Shop now",
}


class FakeAi:
    name = "fake"

    def complete(self, prompt):
        return json.dumps(GOOD)


@pytest.fixture
def client():
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        r = c.post(
            "/api/v1/auth/signup",
            json={"email": "smoke@example.com", "password": "blue-River-42", "display_name": "Smoke"},
        )
        assert r.status_code == 201, r.text
        c.post("/api/v1/auth/logout")
        yield c
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(
        bind=engine
    )  # later test files expect the tables to exist (they use the app without its start-up)


def _send(client):
    def send(method, path, body=None):
        r = client.request(method, path, json=body)
        return r.status_code, (r.json() if r.content else None)

    return send


@pytest.mark.tc("REG-001")
def test_ai_text_passes_and_tidies_up(client, monkeypatch, capsys):
    monkeypatch.setattr("app.api.v1.products.providers_from_settings", lambda settings: [FakeAi()])
    assert ai_smoke.run(_send(client), "smoke@example.com", "blue-River-42") == 0
    out = capsys.readouterr().out
    assert "source: fake" in out
    assert "PASS" in out
    assert "blue-River-42" not in out  # the password is never printed
    assert all(b["is_archived"] for b in client.get("/api/v1/brands?include_archived=true").json())
    assert client.get("/api/v1/products").json() == []


class BrandQuotingAi:
    """Real models often name the brand; the smoke brand must survive the grounding checks when they do."""

    name = "quoting"

    def complete(self, prompt):
        brand = re.search(r'"brand": "([^"]*)"', prompt).group(1)
        return json.dumps({**GOOD, "description": f"From {brand}: " + GOOD["description"], "tagline": f"By {brand}"})


@pytest.mark.tc("REG-001")
def test_ai_text_that_names_the_brand_passes(client, monkeypatch, capsys):
    monkeypatch.setattr("app.api.v1.products.providers_from_settings", lambda settings: [BrandQuotingAi()])
    assert ai_smoke.run(_send(client), "smoke@example.com", "blue-River-42") == 0, capsys.readouterr().out


@pytest.mark.tc("REG-001")
def test_basic_text_fails(client, monkeypatch, capsys):
    monkeypatch.setattr("app.api.v1.products.providers_from_settings", lambda settings: [])
    assert ai_smoke.run(_send(client), "smoke@example.com", "blue-River-42") == 1
    out = capsys.readouterr().out
    assert "source: basic" in out
    assert "FAIL" in out


def test_wrong_password_fails_without_creating_anything(client, capsys):
    assert ai_smoke.run(_send(client), "smoke@example.com", "wrong-password-1") == 1
    assert "sign in failed" in capsys.readouterr().out.lower()
