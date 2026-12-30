import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("pydantic_settings")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from tests.support.plugin import make_app

app = make_app()


GOOD = {"email": "Rina@Example.com", "password": "blue-River-42", "display_name": "Rina"}


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _signup(client, **over):
    return client.post("/api/v1/auth/signup", json={**GOOD, **over})


@pytest.mark.tc("API-AUTH-001")
def test_signup_signs_in_and_normalizes_email(client):
    r = _signup(client, email="new1@example.com")
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "new1@example.com"
    assert "password" not in body
    assert "password_hash" not in body
    me = client.get("/api/v1/users/me")
    assert me.status_code == 200
    assert me.json()["display_name"] == "Rina"
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


@pytest.mark.tc("API-AUTH-002")
def test_duplicate_email_conflict_ignores_case(client):
    assert _signup(client, email="dup@example.com").status_code == 201
    r = _signup(client, email="DUP@example.com")
    assert r.status_code == 409


@pytest.mark.parametrize(
    "over",
    [
        {"email": "nope"},
        {"password": "short"},
        {"password": "12345678"},
        {"display_name": "   "},
    ],
)
@pytest.mark.tc("API-AUTH-003")
def test_signup_validation(client, over):
    assert _signup(client, **{"email": "v@example.com", **over}).status_code == 422


@pytest.mark.tc("API-AUTH-004", "API-AUTH-005", "API-AUTH-007", "SEC-AUTHN-003")
def test_login_logout_cycle(client):
    _signup(client, email="cycle@example.com")
    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/users/me").status_code == 401

    bad = client.post("/api/v1/auth/login", json={"email": "cycle@example.com", "password": "wrong-pass-1"})
    assert bad.status_code == 401
    unknown = client.post("/api/v1/auth/login", json={"email": "ghost@example.com", "password": "x"})
    assert unknown.status_code == 401
    # does not reveal which emails exist (only the request id may differ)
    assert {k: v for k, v in bad.json()["error"].items() if k != "request_id"} == {
        k: v for k, v in unknown.json()["error"].items() if k != "request_id"
    }

    ok = client.post("/api/v1/auth/login", json={"email": " CYCLE@example.com", "password": GOOD["password"]})
    assert ok.status_code == 200
    assert client.get("/api/v1/users/me").status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/users/me").status_code == 401


@pytest.mark.tc("API-AUTH-007")
def test_logout_requires_sign_in(client):
    assert client.post("/api/v1/auth/logout").status_code == 401


@pytest.mark.tc("API-AUTH-007")
def test_old_token_stops_working_after_logout(client):
    _signup(client, email="tok@example.com")
    token = client.cookies.get("adbanao_session")
    client.post("/api/v1/auth/logout")
    client.cookies.set("adbanao_session", token)
    assert client.get("/api/v1/users/me").status_code == 401


@pytest.mark.tc("API-AUTH-010")
def test_profile_update_persists_in_database(client):
    _signup(client, email="prof@example.com")
    r = client.patch(
        "/api/v1/users/me",
        json={
            "display_name": "Rina Akter",
            "business_name": "Rina's Pickles",
            "phone": "01700000000",
            "language": "bn",
        },
    )
    assert r.status_code == 200
    # a fresh sign-in (new session, new request) reads the stored values back
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={"email": "prof@example.com", "password": GOOD["password"]})
    me = client.get("/api/v1/users/me").json()
    assert me["display_name"] == "Rina Akter"
    assert me["business_name"] == "Rina's Pickles"
    assert me["phone"] == "01700000000"
    assert me["language"] == "bn"


@pytest.mark.tc("API-AUTH-010")
def test_profile_partial_update_and_clear(client):
    _signup(client, email="part@example.com", business_name="Shop")
    client.patch("/api/v1/users/me", json={"phone": "123"})
    me = client.get("/api/v1/users/me").json()
    assert me["business_name"] == "Shop"
    assert me["phone"] == "123"
    client.patch("/api/v1/users/me", json={"phone": None})
    assert client.get("/api/v1/users/me").json()["phone"] is None


@pytest.mark.tc("API-AUTH-010", "SEC-AUTHZ-003")
def test_profile_rejects_bad_values(client):
    _signup(client, email="bad@example.com")
    assert client.patch("/api/v1/users/me", json={"language": "fr"}).status_code == 422
    assert client.patch("/api/v1/users/me", json={"display_name": " "}).status_code == 422
    assert client.patch("/api/v1/users/me", json={"email": "x@y.com"}).status_code == 200  # ignored field
    assert client.get("/api/v1/users/me").json()["email"] == "bad@example.com"


@pytest.mark.tc("API-AUTH-014")
def test_profile_needs_sign_in(client):
    client.cookies.clear()
    assert client.get("/api/v1/users/me").status_code == 401
    assert client.patch("/api/v1/users/me", json={"phone": "1"}).status_code == 401


@pytest.mark.tc("API-AUTH-009")
def test_change_password(client):
    _signup(client, email="pw@example.com")
    assert (
        client.post(
            "/api/v1/users/me/password", json={"current_password": "wrong", "new_password": "fresh-Pass-77"}
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/users/me/password", json={"current_password": GOOD["password"], "new_password": "fresh-Pass-77"}
        ).status_code
        == 204
    )
    client.post("/api/v1/auth/logout")
    assert (
        client.post("/api/v1/auth/login", json={"email": "pw@example.com", "password": GOOD["password"]}).status_code
        == 401
    )
    assert (
        client.post("/api/v1/auth/login", json={"email": "pw@example.com", "password": "fresh-Pass-77"}).status_code
        == 200
    )


@pytest.mark.tc("API-AUTH-015")
def test_users_cannot_see_each_other(client):
    _signup(client, email="a1@example.com", display_name="A")
    client.post("/api/v1/auth/logout")
    _signup(client, email="b1@example.com", display_name="B")
    assert client.get("/api/v1/users/me").json()["display_name"] == "B"


@pytest.mark.tc("SEC-HDR-002")
def test_cors_allows_the_frontend_with_cookies(client):
    r = client.options(
        "/api/v1/users/me",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert r.headers["access-control-allow-credentials"] == "true"
    assert "PATCH" in r.headers["access-control-allow-methods"]
