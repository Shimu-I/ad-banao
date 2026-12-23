"""Security headers and CSRF at the API (P2-12): SEC-HDR-001 and SEC-CSRF-001 in docs/testing/security.md."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security_policy import app_csp, inline_script_hashes, is_legacy_page, legacy_csp
from app.main import create_app
from tests.api.conftest import PASSWORD, sign_up, unique_email

ME = "/api/v1/users/me"
LOGOUT = "/api/v1/auth/logout"
LOGIN = "/api/v1/auth/login"
SIGNUP = "/api/v1/auth/signup"
CSRF = "csrf_token"


@pytest.fixture
def signed_in(anonymous: httpx.Client) -> httpx.Client:
    sign_up(anonymous, unique_email("csrf"))
    return anonymous


# ------------------------------------------------------------------------------------------ SEC-HDR-001


@pytest.mark.tc("SEC-HDR-001")
@pytest.mark.parametrize("path", ["/health", ME, "/api/v1/ads"])
def test_headers_every_response_carries_the_security_headers(anonymous, path):
    response = anonymous.get(path)

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in response.headers["permissions-policy"]
    assert "geolocation=()" in response.headers["permissions-policy"]


@pytest.mark.tc("SEC-HDR-001")
def test_headers_csp_limits_the_api_to_itself_and_forbids_framing(anonymous):
    csp = anonymous.get(ME).headers["content-security-policy"]
    directives = {part.split()[0]: part.split()[1:] for part in csp.split("; ")}

    assert directives["default-src"] == ["'self'"]
    assert directives["img-src"] == ["'self'", "data:", "blob:"]
    assert directives["frame-ancestors"] == ["'none'"]
    assert directives["object-src"] == ["'none'"]
    assert "'unsafe-inline'" not in directives["script-src"]
    assert "'unsafe-eval'" not in directives["script-src"]


@pytest.mark.tc("SEC-HDR-001")
def test_headers_error_answers_carry_them_too(api_app):
    response = TestClient(api_app).get("/api/v1/does-not-exist")  # not in the OpenAPI schema, so no validated client

    assert response.status_code == 404
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


@pytest.mark.tc("SEC-HDR-001")
def test_headers_hsts_is_sent_in_production_only(monkeypatch, api_app):
    assert "strict-transport-security" not in TestClient(api_app).get("/health").headers

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("COOKIE_DOMAIN", "")
    get_settings.cache_clear()
    try:
        monkeypatch.setattr("app.main.check_production_settings", lambda settings: None)
        production = create_app()
    finally:
        get_settings.cache_clear()
    header = TestClient(production).get("/health").headers["strict-transport-security"]

    assert "max-age=31536000" in header
    assert "includeSubDomains" in header


@pytest.mark.tc("SEC-HDR-001")
def test_headers_old_pages_get_the_looser_script_policy(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<h1>old page</h1>")
    monkeypatch.setenv("FRONTEND_DIR", str(tmp_path))
    monkeypatch.setenv("WEB_DIR", str(tmp_path / "no-web"))
    get_settings.cache_clear()
    try:
        old = create_app()
    finally:
        get_settings.cache_clear()
    response = TestClient(old).get("/")

    assert response.status_code == 200
    assert "script-src 'self' 'unsafe-inline'" in response.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


@pytest.mark.tc("SEC-HDR-001")
def test_headers_inline_scripts_of_the_react_page_are_allowed_by_hash_only(tmp_path):
    index = tmp_path / "index.html"
    index.write_text(
        '<script>var theme = 1;</script><script src="/x.js"></script><script type="text/plain">no</script>'
        '<script type="module" src="/m.js"></script>'
    )

    hashes = inline_script_hashes(index.read_text())
    policy = app_csp(index)

    assert len(hashes) == 1
    assert hashes[0].startswith("'sha256-")
    assert f"script-src 'self' {hashes[0]};" in policy
    assert "unsafe-inline" not in policy.split("style-src")[0]


@pytest.mark.tc("SEC-HDR-001")
def test_headers_the_built_react_page_policy_covers_its_inline_script():
    index = Path(__file__).resolve().parents[3] / "web" / "index.html"

    assert inline_script_hashes(index.read_text()), "web/index.html has an inline theme script the policy must hash"
    assert "'unsafe-inline'" in legacy_csp()


# ------------------------------------------------------------------------------------------ SEC-CSRF-001


@pytest.mark.tc("SEC-CSRF-001")
def test_csrf_first_response_sets_a_readable_token_cookie(anonymous):
    response = anonymous.get("/health")

    cookie = next(c for c in response.headers.get_list("set-cookie") if c.startswith(f"{CSRF}="))
    flags = [part.strip().lower() for part in cookie.split(";")]
    assert "httponly" not in flags  # the page's script must read it
    assert "samesite=lax" in flags
    assert "path=/" in flags
    assert len(cookie.split("=", 1)[1].split(";")[0]) >= 32


@pytest.mark.tc("SEC-CSRF-001")
def test_csrf_token_stays_the_same_once_set(anonymous):
    anonymous.get("/health")
    first = anonymous.cookies[CSRF]

    second = anonymous.get("/health")

    assert anonymous.cookies[CSRF] == first
    assert not any(c.startswith(f"{CSRF}=") for c in second.headers.get_list("set-cookie"))


@pytest.mark.tc("SEC-CSRF-001")
@pytest.mark.parametrize(("method", "path"), [("post", LOGOUT), ("patch", ME), ("delete", "/api/v1/users/me/avatar")])
def test_csrf_signed_in_change_without_the_header_is_refused(signed_in, method, path):
    response = getattr(signed_in, method)(path, headers={"X-CSRF-Token": ""})

    assert response.status_code == 403
    assert response.json()["code"] == "csrf_token"


@pytest.mark.tc("SEC-CSRF-001")
def test_csrf_signed_in_change_with_another_token_is_refused_and_does_nothing(signed_in):
    response = signed_in.post(LOGOUT, headers={"X-CSRF-Token": "forged-by-another-site"})

    assert response.status_code == 403
    assert signed_in.get(ME).status_code == 200  # still signed in


@pytest.mark.tc("SEC-CSRF-001")
def test_csrf_signed_in_change_with_the_cookie_token_goes_through(signed_in):
    response = signed_in.post(LOGOUT, headers={"X-CSRF-Token": signed_in.cookies[CSRF]})

    assert response.status_code in (200, 204)
    assert signed_in.get(ME).status_code == 401


@pytest.mark.tc("SEC-CSRF-001")
def test_csrf_reading_needs_no_token(signed_in):
    assert signed_in.get(ME, headers={"X-CSRF-Token": ""}).status_code == 200


@pytest.mark.tc("SEC-CSRF-001")
def test_csrf_signing_up_needs_no_token_before_there_is_a_session(anonymous):
    response = anonymous.post(
        SIGNUP,
        json={"email": unique_email("fresh"), "password": PASSWORD, "display_name": "Fresh"},
        headers={"X-CSRF-Token": ""},
    )

    assert response.status_code == 201


@pytest.mark.tc("SEC-CSRF-001")
def test_csrf_a_change_from_another_site_is_refused_even_without_a_session(anonymous):
    response = anonymous.post(
        SIGNUP,
        json={"email": unique_email("evil"), "password": PASSWORD, "display_name": "Evil"},
        headers={"Origin": "https://evil.example"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "csrf_origin"


@pytest.mark.tc("SEC-CSRF-001")
def test_csrf_the_sites_own_origin_is_accepted(anonymous):
    response = anonymous.post(
        SIGNUP,
        json={"email": unique_email("own"), "password": PASSWORD, "display_name": "Own"},
        headers={"Origin": "http://testserver"},
    )

    assert response.status_code == 201


@pytest.mark.tc("SEC-CSRF-001")
def test_csrf_the_refusal_hands_a_client_without_a_cookie_a_new_one(signed_in):
    signed_in.cookies.delete(CSRF)

    response = signed_in.post(LOGOUT, headers={"X-CSRF-Token": "x"})

    assert response.status_code == 403
    assert any(c.startswith(f"{CSRF}=") for c in response.headers.get_list("set-cookie"))


@pytest.mark.tc("SEC-CSRF-001")
def test_csrf_the_refusal_carries_the_security_headers_and_request_id(signed_in):
    response = signed_in.post(LOGOUT, headers={"X-CSRF-Token": "nope"})

    assert response.status_code == 403
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.json()["request_id"] == response.headers["x-request-id"]


@pytest.mark.tc("SEC-HDR-001")
@pytest.mark.parametrize(
    ("path", "legacy"),
    [
        ("/", True),
        ("/index.html", True),
        ("/next/legacy/home", False),  # the old copies are gone; any /next address is the React app
        ("/next/", False),
        ("/next/create", False),
        ("/api/v1/users/me", False),
        ("/health", False),
        ("/openapi.json", False),
    ],
)
def test_headers_only_old_pages_get_the_looser_policy(path, legacy):
    assert is_legacy_page(path) is legacy
