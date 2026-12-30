"""AUTH and session cases (docs/testing/api.md, API-AUTH-001..013)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.models import User, UserSession
from tests.api.conftest import ADMIN_EMAIL, PASSWORD, photo_bytes, sign_up, unique_email

SIGNUP = "/api/v1/auth/signup"
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/users/me"


def _sessions(db_session, email):
    user_id = db_session.scalar(select(User.id).where(User.email == email))
    return db_session.scalar(select(func.count()).select_from(UserSession).where(UserSession.user_id == user_id))


@pytest.mark.tc("API-AUTH-001")
def test_sign_up_returns_the_user_and_a_safe_session_cookie(anonymous):
    response = anonymous.post(
        SIGNUP, json={"email": "New.Seller@Example.test", "password": PASSWORD, "display_name": "Nadia"}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new.seller@example.test"
    assert not [key for key in body if "password" in key]
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("adbanao_session=")
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie or "SameSite=Lax" in cookie
    assert "Path=/" in cookie
    assert "Secure" not in cookie


@pytest.mark.tc("API-AUTH-001")
def test_the_session_cookie_is_secure_in_production(monkeypatch, new_client):
    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    try:
        response = new_client().post(
            # Production refuses reserved domains such as example.test (UT-EMAIL-009), so use an ordinary one.
            SIGNUP,
            json={"email": "prod-cookie@adbanao-shop.com", "password": PASSWORD, "display_name": "P"},
        )
    finally:
        get_settings.cache_clear()

    assert response.status_code == 201
    assert "Secure" in response.headers["set-cookie"]


@pytest.mark.tc("API-AUTH-002")
def test_duplicate_email_is_refused_whatever_the_case(anonymous, new_client):
    sign_up(anonymous, "A@x.co")

    response = new_client().post(SIGNUP, json={"email": "a@x.co", "password": PASSWORD, "display_name": "Again"})

    assert response.status_code == 409
    assert "already exists" in str(response.json()["error"]["message"])


@pytest.mark.tc("API-AUTH-003")
def test_weak_password_is_refused_with_the_policy(anonymous):
    response = anonymous.post(SIGNUP, json={"email": unique_email("weak"), "password": "12345678", "display_name": "W"})

    assert response.status_code == 422
    assert "password" in str(response.json()["error"]["details"]).lower()


@pytest.mark.tc("API-AUTH-004")
def test_sign_in_sets_a_new_cookie_and_creates_a_session(anonymous, new_client, db_session):
    email = unique_email("login")
    sign_up(anonymous, email)
    before = _sessions(db_session, email)

    response = new_client().post(LOGIN, json={"email": email, "password": PASSWORD})

    assert response.status_code == 200
    assert response.headers["set-cookie"].startswith("adbanao_session=")
    assert _sessions(db_session, email) == before + 1


@pytest.mark.tc("API-AUTH-005")
def test_wrong_password_and_unknown_email_get_the_same_answer(anonymous, new_client):
    email = unique_email("known")
    sign_up(anonymous, email)

    wrong = new_client().post(LOGIN, json={"email": email, "password": "not-the-Password-1"})
    unknown = new_client().post(LOGIN, json={"email": unique_email("nobody"), "password": "not-the-Password-1"})

    assert wrong.status_code == unknown.status_code == 401
    assert {k: v for k, v in wrong.json()["error"].items() if k != "request_id"} == {
        k: v for k, v in unknown.json()["error"].items() if k != "request_id"
    }


@pytest.mark.tc("API-AUTH-006")
def test_a_suspended_user_is_refused(user_a, admin):
    suspend = admin.patch(f"/api/v1/admin/users/{user_a.user['id']}", json={"is_active": False})
    assert suspend.status_code == 200, suspend.text

    response = user_a.client.get(ME)

    assert response.status_code == 403
    assert "suspended" in str(response.json()["error"]["message"]).lower()


@pytest.mark.tc("API-AUTH-007")
def test_sign_out_ends_the_session_and_clears_the_cookie(anonymous):
    sign_up(anonymous, unique_email("out"))

    response = anonymous.post("/api/v1/auth/logout")
    after = anonymous.get(ME)

    assert response.status_code == 204
    assert 'adbanao_session=""' in response.headers["set-cookie"] or "Max-Age=0" in response.headers["set-cookie"]
    assert after.status_code == 401


@pytest.mark.tc("API-AUTH-008")
def test_an_expired_session_is_refused_and_deleted(anonymous, db_session):
    email = unique_email("expired")
    sign_up(anonymous, email)
    user_id = db_session.scalar(select(User.id).where(User.email == email))
    for row in db_session.scalars(select(UserSession).where(UserSession.user_id == user_id)):
        row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()

    response = anonymous.get(ME)

    assert response.status_code == 401
    assert "Session expired" in str(response.json()["error"]["message"])
    assert _sessions(db_session, email) == 0


@pytest.mark.tc("API-AUTH-009")
def test_changing_the_password_retires_the_old_one(anonymous, new_client):
    email = unique_email("change")
    sign_up(anonymous, email)
    other = new_client()
    other.post(LOGIN, json={"email": email, "password": PASSWORD})
    assert other.get(ME).status_code == 200

    response = anonymous.post(
        "/api/v1/users/me/password", json={"current_password": PASSWORD, "new_password": "green-Field-77"}
    )
    old = new_client().post(LOGIN, json={"email": email, "password": PASSWORD})
    new = new_client().post(LOGIN, json={"email": email, "password": "green-Field-77"})

    assert response.status_code == 204
    assert old.status_code == 401
    assert new.status_code == 200
    assert other.get(ME).status_code == 401  # the other browser is signed out
    assert anonymous.get(ME).status_code == 200  # the one that changed the password stays


@pytest.mark.tc("API-AUTH-010")
def test_profile_update_saves_name_and_language(anonymous):
    sign_up(anonymous, unique_email("profile"))

    saved = anonymous.patch(ME, json={"display_name": "Rumana", "language": "bn"})
    refused = anonymous.patch(ME, json={"language": "fr"})

    assert saved.status_code == 200
    assert saved.json()["display_name"] == "Rumana"
    assert saved.json()["language"] == "bn"
    assert anonymous.get(ME).json()["language"] == "bn"
    assert refused.status_code == 422


@pytest.mark.tc("API-AUTH-011")
def test_avatar_upload_get_and_delete(anonymous):
    sign_up(anonymous, unique_email("avatar"))
    png = photo_bytes((400, 400), "PNG")

    upload = anonymous.post("/api/v1/users/me/avatar", files={"file": ("a.png", png, "image/png")})
    shown = anonymous.get("/api/v1/users/me/avatar")
    deleted = anonymous.delete("/api/v1/users/me/avatar")

    assert upload.status_code == 200
    assert shown.status_code == 200
    assert shown.headers["content-type"].startswith("image/")
    assert len(shown.content) > 0
    assert deleted.status_code == 200
    assert deleted.json()["has_avatar"] is False


@pytest.mark.tc("API-AUTH-012")
def test_admin_sign_in_needs_the_secret_word(new_client, db_session):
    client = new_client()
    sign_up(client, ADMIN_EMAIL, "Boss")
    form = {"email": ADMIN_EMAIL, "password": PASSWORD}

    verified = new_client()

    wrong = new_client().post("/api/v1/auth/admin-login", json={**form, "secret_word": "guess"})
    right = verified.post("/api/v1/auth/admin-login", json={**form, "secret_word": "boss-secret-1"})

    assert wrong.status_code == 401
    assert right.status_code == 200
    assert verified.get("/api/v1/admin/overview").status_code == 200
    sessions = db_session.scalars(select(UserSession).where(UserSession.user_id == right.json()["id"])).all()
    assert [session.admin_verified for session in sessions].count(True) == 1


@pytest.mark.tc("API-AUTH-013")
def test_admin_routes_need_an_admin_verified_session(anonymous, user_a, new_client, admin):
    plain_admin = new_client()
    assert plain_admin.post(LOGIN, json={"email": ADMIN_EMAIL, "password": PASSWORD}).status_code == 200

    answers = [client.get("/api/v1/admin/overview") for client in (anonymous, user_a.client, plain_admin, admin)]

    assert [answer.status_code for answer in answers] == [401, 403, 403, 200]
    assert answers[1].json()["error"]["message"] == "Admins only."
    assert answers[2].json()["error"]["message"] == "Admin sign-in required."


@pytest.mark.tc("API-AUTH-013", "API-ADMIN-006")
def test_the_admin_session_route_says_who_may_use_the_console(anonymous, user_a, new_client, admin):
    plain_admin = new_client()
    assert plain_admin.post(LOGIN, json={"email": ADMIN_EMAIL, "password": PASSWORD}).status_code == 200

    answers = [client.get("/api/v1/admin/session") for client in (anonymous, user_a.client, plain_admin, admin)]

    assert [answer.status_code for answer in answers] == [401, 403, 403, 204]
    assert answers[3].content == b""


@pytest.mark.tc("API-AUTH-013")
@pytest.mark.readonly
def test_admin_routes_refuse_an_anonymous_caller(anonymous):
    assert anonymous.get("/api/v1/admin/overview").status_code == 401


@pytest.mark.tc("API-FUZZ-001")
@pytest.mark.parametrize(
    ("path", "extra"),
    [
        (LOGIN, {"password": PASSWORD}),
        ("/api/v1/auth/admin-login", {"password": PASSWORD, "secret_word": "word"}),
        ("/api/v1/auth/password/forgot", {}),
    ],
)
def test_an_email_with_a_nul_character_is_refused_not_a_server_error(anonymous, path, extra):
    # PostgreSQL text cannot hold NUL; Schemathesis found these answering 500 there (CI, 2026-12-18).
    response = anonymous.post(path, json={"email": "a\u0000@example.test", **extra})

    assert response.status_code == 422
