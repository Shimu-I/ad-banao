"""Rate limits on the sign-in and AI routes (docs/testing: API-RATE-001, SEC-AUTHN-002; P2-09)."""

import pytest
from sqlalchemy import select

from app.api.registry import VERSIONED_ROUTERS
from app.api.v1.limits import get_rate_limiter
from app.core.config import Settings, get_settings
from app.db.models import AuditEvent

LOGIN = "/api/v1/auth/login"
WRONG = "wrong-Pass-1"


@pytest.fixture
def limits_on(api_app, clock):
    """Limits as in production (the other tests share one address and run without); time stands still."""
    del api_app.dependency_overrides[get_rate_limiter]
    yield
    get_settings.cache_clear()


def _refused(response):
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "rate_limited"
    assert 0 < int(response.headers["Retry-After"]) <= 300


def _login(client, email, password=WRONG, **headers):
    return client.post(LOGIN, json={"email": email, "password": password}, headers=headers)


@pytest.mark.tc("API-RATE-001")
@pytest.mark.tc("SEC-AUTHN-002")
def test_the_eleventh_sign_in_from_one_address_is_refused_and_recorded(anonymous, limits_on, db_session):
    tries = [_login(anonymous, f"nobody{number}@example.com") for number in range(11)]

    assert [response.status_code for response in tries[:10]] == [401] * 10
    _refused(tries[10])
    lines = db_session.scalars(select(AuditEvent).where(AuditEvent.action == "rate_limited")).all()
    assert [line.detail for line in lines] == ["auth:login, one address"]


@pytest.mark.tc("SEC-AUTHN-002")
def test_the_sixth_sign_in_to_one_account_is_refused_from_any_address(user_a, new_client, limits_on, monkeypatch):
    monkeypatch.setenv("APP_CLIENT_IP_HEADER", "X-Real-Client")
    get_settings.cache_clear()
    email = user_a.client.get("/api/v1/users/me").json()["email"]
    guesser = new_client()

    tries = [_login(guesser, email.upper(), **{"X-Real-Client": f"203.0.113.{number}"}) for number in range(5)]
    right_password = _login(guesser, email, "blue-River-42", **{"X-Real-Client": "198.51.100.9"})

    assert [response.status_code for response in tries] == [401] * 5
    _refused(right_password)  # a guesser must not learn that the sixth guess was right


@pytest.mark.tc("SEC-AUTHN-002")
def test_a_made_up_client_address_header_is_ignored(anonymous, limits_on):
    tries = [
        _login(anonymous, f"nobody{number}@example.com", **{"CF-Connecting-IP": f"203.0.113.{number}"})
        for number in range(11)
    ]

    _refused(tries[10])


@pytest.mark.tc("API-RATE-001")
@pytest.mark.parametrize(
    ("path", "body", "allowed"),
    [
        ("/auth/admin-login", {"email": "boss@example.com", "password": WRONG, "secret_word": "guess"}, 5),
        ("/auth/signup", {"email": "bad", "password": "x", "display_name": "x"}, 5),
        ("/auth/password/forgot", {"email": "someone@example.com"}, 5),
        ("/auth/password/reset", {"token": "guess", "new_password": "blue-River-43"}, 10),
        ("/auth/signup/verify", {"signup_token": "guess", "code": "123456"}, 20),
    ],
)
def test_every_route_that_can_be_guessed_at_has_a_limit(anonymous, limits_on, path, body, allowed):
    before = [anonymous.post(f"/api/v1{path}", json=body).status_code for _ in range(allowed)]

    assert 429 not in before
    _refused(anonymous.post(f"/api/v1{path}", json=body))


@pytest.mark.tc("API-RATE-001")
def test_ai_routes_share_one_limit_per_person(user_a, user_b, limits_on):
    copy = f"/api/v1/products/{user_a.product['id']}/generate-copy"
    before = [user_a.client.post(copy).status_code for _ in range(20)]

    assert before == [200] * 20
    _refused(user_a.client.post(copy))
    _refused(user_a.client.post(f"/api/v1/products/{user_a.product['id']}/ads", json={}))
    assert user_b.client.post(f"/api/v1/products/{user_b.product['id']}/generate-copy").status_code == 200
    assert user_a.client.get("/api/v1/ads").status_code == 200


@pytest.mark.tc("API-RATE-001")
def test_no_guessable_or_ai_route_is_forgotten():
    limited = {
        route.path
        for router in VERSIONED_ROUTERS
        for route in router.routes
        if any(dependency.call.__name__ == "check_rate_limit" for dependency in route.dependant.dependencies)
    }

    assert limited == {
        "/auth/signup",
        "/auth/signup/verify",
        "/auth/signup/resend",
        "/auth/login",
        "/auth/admin-login",
        "/auth/email/send",
        "/auth/email/verify",
        "/auth/password/forgot",
        "/auth/password/reset",
        "/products/{product_id}/ads",
        "/products/{product_id}/cutout",
        "/products/{product_id}/generate-copy",
        "/products/{product_id}/image",
        "/brands/{brand_id}/logo",
        "/ads/{ad_id}/rewrite",
        "/ads/{ad_id}/fix",
        "/ads/{ad_id}/ai-background",
        "/ads/{ad_id}/versions/{version_no}/opinion",
        "/render/preview",
        "/briefs/draft",
        "/briefs/{brief_id}/variants",
    }


@pytest.mark.tc("SEC-AUTHN-002")
def test_limits_are_on_unless_switched_off_and_never_off_online(monkeypatch):
    monkeypatch.delenv("APP_RATE_LIMITS", raising=False)

    assert Settings(_env_file=None).app.rate_limits is True
    problems = Settings(_env_file=None, app_env="production", app_rate_limits=False).production_problems()
    assert any("APP_RATE_LIMITS" in problem for problem in problems)
