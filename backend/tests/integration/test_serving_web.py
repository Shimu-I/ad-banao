"""The built React app is served under /next/, with index.html for page routes. The old page addresses lead to it."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.support.plugin import make_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><html><body>REACT-APP</body></html>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    monkeypatch.setenv("WEB_DIR", str(tmp_path))
    get_settings.cache_clear()
    with TestClient(make_app()) as c:
        yield c
    get_settings.cache_clear()


def test_the_app_is_served_at_next(client):
    r = client.get("/next/")
    assert r.status_code == 200
    assert "REACT-APP" in r.text


def test_a_page_route_gets_index_html_so_the_router_can_handle_it(client):
    r = client.get("/next/profile/settings")
    assert r.status_code == 200
    assert "REACT-APP" in r.text


def test_assets_are_served_and_missing_assets_are_404(client):
    assert client.get("/next/assets/app.js").status_code == 200
    assert client.get("/next/assets/missing.js").status_code == 404


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("/", "/next/"),
        ("/index.html", "/next/"),
        ("/profile.html", "/next/profile"),
        ("/dashboard.html", "/next/dashboard"),
        ("/create.html", "/next/create"),
        ("/admin.html", "/next/admin"),
        ("/admin-login.html", "/next/admin-login"),
    ],
)
def test_the_old_page_addresses_lead_to_the_react_app(client, old, new):
    r = client.get(old, follow_redirects=False)
    assert r.status_code == 307
    assert r.headers["location"] == new
    assert "REACT-APP" in client.get(old).text


def test_a_redirect_keeps_the_query(client):
    assert client.get("/index.html?lang=bn", follow_redirects=False).headers["location"] == "/next/?lang=bn"


def test_the_api_still_works_beside_the_app(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/v1/users/me").status_code == 401


def test_without_a_build_there_is_no_next_route_and_no_redirects(tmp_path, monkeypatch):
    monkeypatch.setenv("WEB_DIR", str(tmp_path))  # an empty folder: no index.html
    get_settings.cache_clear()
    with TestClient(make_app()) as c:
        assert c.get("/next/").status_code == 404
        assert c.get("/", follow_redirects=False).status_code == 404
    get_settings.cache_clear()


def test_hashed_assets_are_cached_for_a_year_and_the_page_is_always_checked(client):
    asset = client.get("/next/assets/app.js")
    assert asset.headers["cache-control"] == "public, max-age=31536000, immutable"
    for path in ("/next/", "/next/profile"):
        assert client.get(path).headers["cache-control"] == "no-cache"


def test_big_text_answers_are_compressed(client, tmp_path):
    (tmp_path / "assets" / "big.js").write_text("console.log('x');" * 500)
    r = client.get("/next/assets/big.js", headers={"accept-encoding": "gzip"})
    assert r.headers["content-encoding"] == "gzip"


def test_every_picture_the_app_points_at_is_in_the_public_folder():
    root = Path(__file__).resolve().parents[3] / "web"
    wanted = {
        name
        for path in (root / "src").rglob("*")
        if path.suffix in {".ts", ".tsx", ".css", ".html"}
        for name in re.findall(r"/next/img/([\w.-]+)", path.read_text(encoding="utf-8"))
    }
    assert wanted, "the app is expected to use some pictures"
    assert wanted <= {p.name for p in (root / "public" / "img").iterdir()}


def test_the_manifest_has_its_own_type_so_browsers_offer_to_install_the_app(client, tmp_path):
    (tmp_path / "manifest.webmanifest").write_text('{"name": "AdBanao"}')
    answer = client.get("/next/manifest.webmanifest")
    assert answer.status_code == 200
    assert answer.headers["content-type"].startswith("application/manifest+json")
