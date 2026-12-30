"""scripts/big_photo_check.py: a 16 MP photo is uploaded, an ad made and edited 5 times without a server error."""

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from app.db.session import Base
from tests.support.plugin import make_app, shared_engine, use_ai_providers

app = make_app()
engine = shared_engine()

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("big_photo_check", ROOT / "scripts" / "big_photo_check.py")
big_photo_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(big_photo_check)


@pytest.fixture
def client(monkeypatch):
    use_ai_providers(app, monkeypatch, [])  # basic text, no AI calls
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        r = c.post(
            "/api/v1/auth/signup", json={"email": "big@example.com", "password": "blue-River-42", "display_name": "Big"}
        )
        assert r.status_code == 201, r.text
        c.post("/api/v1/auth/logout")
        yield c
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(
        bind=engine
    )  # later test files expect the tables to exist (they use the app without its start-up)


def _send(client):
    def send(method, path, body=None, file=None):
        r = client.request(method, path, json=body, files={"file": file} if file else None)
        return r.status_code, (r.json() if r.content else None)

    return send


@pytest.mark.tc("REG-003")
def test_the_photo_is_a_16_megapixel_jpeg_of_several_mb():
    import io

    from PIL import Image

    photo = big_photo_check.big_jpeg()
    with Image.open(io.BytesIO(photo)) as im:
        assert im.format == "JPEG"
        assert im.width * im.height >= 16_000_000
    assert len(photo) >= 4_000_000


@pytest.mark.tc("REG-003")
def test_a_big_photo_survives_upload_create_and_five_edits(client, capsys):
    code = big_photo_check.run(_send(client), "big@example.com", "blue-River-42", big_photo_check.big_jpeg())
    out = capsys.readouterr().out
    assert code == 0, out
    assert out.count("PASS edit") == 5
    assert "FAIL" not in out
    assert "blue-River-42" not in out
    assert client.get("/api/v1/products").json()["items"] == []  # tidied up


@pytest.mark.tc("LINT-ALL-027")
def test_a_failed_step_stops_and_fails(client, capsys):
    assert big_photo_check.run(_send(client), "big@example.com", "wrong-password-1", b"x") == 1
    assert "FAIL sign in" in capsys.readouterr().out
