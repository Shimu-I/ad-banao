"""The built React app is served at /, with index.html for page routes. Addresses under /next/ lead to it."""

import gzip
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


@pytest.mark.tc("IT-WEB-001")
def test_the_app_is_served_at_the_root(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "REACT-APP" in r.text


@pytest.mark.tc("IT-WEB-001")
def test_a_page_route_gets_index_html_so_the_router_can_handle_it(client):
    r = client.get("/profile/settings")
    assert r.status_code == 200
    assert "REACT-APP" in r.text


@pytest.mark.tc("IT-WEB-001")
def test_assets_are_served_and_missing_assets_are_404(client):
    assert client.get("/assets/app.js").status_code == 200
    assert client.get("/assets/missing.js").status_code == 404


@pytest.mark.tc("IT-WEB-001")
@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("/next", "/"),
        ("/next/", "/"),
        ("/next/profile", "/profile"),
        ("/next/ads/7", "/ads/7"),
        ("/next/reset?token=a%2Bb", "/reset?token=a%2Bb"),
    ],
)
def test_an_address_from_before_the_app_moved_leads_to_the_same_page_of_this_site(client, old, new):
    r = client.get(old, follow_redirects=False)
    assert r.status_code == 308
    assert r.headers["location"] == new
    assert "REACT-APP" in client.get(old).text


@pytest.mark.tc("IT-WEB-001")
@pytest.mark.parametrize("path", ["//evil.example", "/%2Fevil.example", "/%5Cevil.example", "/%2F%5C/evil.example"])
def test_an_address_from_before_the_app_moved_never_leads_to_another_site(client, path):
    target = client.get(f"/next{path}", follow_redirects=False).headers["location"]
    assert re.match(r"/(?![/\\])", target), target  # a second slash of either kind would name a host


@pytest.mark.tc("IT-WEB-001")
def test_an_address_the_server_does_not_have_is_an_error_not_a_page(client):
    unknown = client.get("/api/v1/does-not-exist")
    assert (unknown.status_code, unknown.json()["error"]["request_id"]) == (404, unknown.headers["X-Request-ID"])
    assert [client.get(path).status_code for path in ("/api/x", "/health/x", "/test/x")] == [404, 404, 404]
    assert client.delete("/api/v1/auth/login").status_code == 405
    assert client.post("/profile").status_code == 404


@pytest.mark.tc("IT-WEB-001")
def test_the_api_still_works_beside_the_app(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/v1/users/me").status_code == 401


@pytest.mark.tc("IT-WEB-001")
def test_without_a_build_there_are_no_pages_and_no_redirects(tmp_path, monkeypatch):
    monkeypatch.setenv("WEB_DIR", str(tmp_path))  # an empty folder: no index.html
    get_settings.cache_clear()
    with TestClient(make_app()) as c:
        assert c.get("/").status_code == 404
        assert c.get("/next/", follow_redirects=False).status_code == 404
    get_settings.cache_clear()


@pytest.mark.tc("IT-WEB-001")
def test_hashed_assets_are_cached_for_a_year_and_the_page_is_always_checked(client):
    asset = client.get("/assets/app.js")
    assert asset.headers["cache-control"] == "public, max-age=31536000, immutable"
    for path in ("/", "/profile"):
        assert client.get(path).headers["cache-control"] == "no-cache"


@pytest.mark.tc("IT-WEB-001")
def test_big_text_answers_are_compressed(client, tmp_path):
    (tmp_path / "assets" / "big.js").write_text("console.log('x');" * 500)
    r = client.get("/assets/big.js", headers={"accept-encoding": "gzip"})
    assert r.headers["content-encoding"] == "gzip"


@pytest.mark.tc("IT-WEB-001")
def test_every_picture_the_app_points_at_is_in_the_public_folder():
    root = Path(__file__).resolve().parents[3] / "web"
    wanted = {
        name
        for path in (root / "src").rglob("*")
        if path.suffix in {".ts", ".tsx", ".css", ".html"}
        for name in re.findall(r"/img/([\w.-]+)", path.read_text(encoding="utf-8"))
    }
    assert wanted, "the app is expected to use some pictures"
    assert wanted <= {p.name for p in (root / "public" / "img").iterdir()}


@pytest.mark.tc("IT-WEB-001")
def test_the_manifest_has_its_own_type_so_browsers_offer_to_install_the_app(client, tmp_path):
    (tmp_path / "manifest.webmanifest").write_text('{"name": "AdBanao"}')
    answer = client.get("/manifest.webmanifest")
    assert answer.status_code == 200
    assert answer.headers["content-type"].startswith("application/manifest+json")


@pytest.mark.tc("IT-WEB-001")
@pytest.mark.parametrize(
    ("name", "kind"), [("run.wasm", "application/wasm"), ("model.onnx", "application/octet-stream")]
)
def test_the_big_files_of_the_cutout_are_sent_as_the_build_compressed_them(client, tmp_path, name, kind):
    (tmp_path / "assets" / name).write_bytes(b"plain" * 1000)
    ready = gzip.compress(b"from the build" * 1000)
    (tmp_path / "assets" / f"{name}.gz").write_bytes(ready)
    small = client.get(f"/assets/{name}", headers={"accept-encoding": "gzip"})
    assert small.content == b"from the build" * 1000
    assert small.headers["content-length"] == str(len(ready))
    assert small.headers["content-type"] == kind
    assert "Accept-Encoding" in small.headers["vary"]
    assert small.headers["cache-control"] == "public, max-age=31536000, immutable"
    plain = client.get(f"/assets/{name}", headers={"accept-encoding": "identity"})
    assert (plain.content, plain.headers.get("content-encoding")) == (b"plain" * 1000, None)


@pytest.mark.tc("IT-WEB-001")
def test_a_big_file_without_a_compressed_copy_is_still_sent(client, tmp_path):
    (tmp_path / "assets" / "run.wasm").write_bytes(b"plain")
    assert client.get("/assets/run.wasm", headers={"accept-encoding": "gzip"}).content == b"plain"
    assert client.get("/assets/gone.wasm", headers={"accept-encoding": "gzip"}).status_code == 404


@pytest.mark.tc("IT-WEB-001")
def test_the_language_files_of_the_reader_are_sent_as_the_build_compressed_them(client, tmp_path):
    folder = tmp_path / "assets" / "reader-1"
    folder.mkdir()
    (folder / "ben.traineddata").write_bytes(b"plain")
    (folder / "ben.traineddata.gz").write_bytes(gzip.compress(b"letters" * 1000))

    answer = client.get("/assets/reader-1/ben.traineddata", headers={"accept-encoding": "gzip"})

    assert answer.content == b"letters" * 1000
    assert answer.headers["content-type"] == "application/octet-stream"
    assert answer.headers["content-encoding"] == "gzip"
