import uuid

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("pydantic_settings")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from tests.support.plugin import make_app, use_ai_providers

app = make_app()


PW = "blue-River-42"
ADMIN_EMAIL = "boss@example.com"
ADMIN_SECRET = "boss-secret-1"
SECOND_EMAIL = "second.boss@example.com"
SECOND_SECRET = "second-secret-1"


def _client():
    return TestClient(app)


def _signup(c, email, name="Person", **extra):
    r = c.post("/api/v1/auth/signup", json={"email": email, "password": PW, "display_name": name, **extra})
    assert r.status_code == 201, r.text
    return r.json()


def _admin_login(c, email=ADMIN_EMAIL, secret=ADMIN_SECRET, password=PW):
    return c.post("/api/v1/auth/admin-login", json={"email": email, "password": password, "secret_word": secret})


def _verified_admin(c, email=ADMIN_EMAIL, secret=ADMIN_SECRET, name="Boss"):
    """Sign up (the first time) and sign in on the admin page."""
    r = c.post("/api/v1/auth/signup", json={"email": email, "password": PW, "display_name": name})
    assert r.status_code in (201, 409), r.text
    assert _admin_login(c, email, secret).status_code == 200
    return c


@pytest.fixture
def admin():
    with _client() as c:
        yield _verified_admin(c)


@pytest.fixture
def member():
    """A normal user with a brand and a product, so the counts have something to show."""
    with _client() as c:
        tag = uuid.uuid4().hex[:12]  # id(c) gets reused by Python, and the test database lives across tests
        email = f"m{tag}@example.com"
        user = _signup(c, email, "Mina Member")
        b = c.post("/api/v1/brands", json={"name": f"B{tag}"}).json()
        c.post("/api/v1/products", json={"brand_id": b["id"], "name": "Thing", "price": "10"})
        c.user = user
        yield c


def _make_ad(member, monkeypatch):
    """Give the member's product a photo and draw one ad from it, without any AI provider."""
    import io

    from PIL import Image

    use_ai_providers(app, monkeypatch, [])
    product = member.get("/api/v1/products").json()["items"][0]
    member.patch(f"/api/v1/products/{product['id']}", json={"key_features": ["Fresh"], "unit": "1 pc"})
    buf = io.BytesIO()
    Image.new("RGB", (800, 800), (30, 120, 70)).save(buf, "JPEG")
    up = member.post(f"/api/v1/products/{product['id']}/image", files={"file": ("p.jpg", buf.getvalue(), "image/jpeg")})
    assert up.status_code == 200, up.text
    r = member.post(f"/api/v1/products/{product['id']}/ads", json={})
    assert r.status_code == 201, r.text


@pytest.mark.tc("API-AUTH-012")
def test_admin_login_cannot_be_used_to_become_admin(member):
    r = member.post(
        "/api/v1/auth/admin-login", json={"email": member.user["email"], "password": PW, "secret_word": "guess-word-1"}
    )
    assert r.status_code == 401
    assert member.get("/api/v1/admin/overview").status_code == 403


@pytest.mark.tc("API-AUTH-013")
def test_signed_out_gets_401_and_normal_user_gets_403(member):
    with _client() as anon:
        for path in [
            "/api/v1/admin/overview",
            "/api/v1/admin/users",
            "/api/v1/admin/activity",
            "/api/v1/admin/export/users.csv",
        ]:
            assert anon.get(path).status_code == 401
    for path in [
        "/api/v1/admin/overview",
        "/api/v1/admin/users",
        "/api/v1/admin/activity",
        "/api/v1/admin/export/users.csv",
        "/api/v1/admin/export/activity.csv",
        "/api/v1/admin/users/1",
    ]:
        assert member.get(path).status_code == 403, path
    assert member.patch("/api/v1/admin/users/1", json={"role": "admin"}).status_code == 403
    assert member.post("/api/v1/admin/users/1/sign-out").status_code == 403


@pytest.mark.tc("API-AUTH-012", "SEC-AUTHN-003")
def test_admin_login_checks_all_three_things(admin):
    with _client() as c:
        wrong = [
            _admin_login(c, secret="not-the-word"),
            _admin_login(c, password="wrong-Pass-1"),
            _admin_login(c, email="nobody@example.com"),
        ]
        c.post("/api/v1/auth/signup", json={"email": "plain@example.com", "password": PW, "display_name": "P"})
        wrong.append(_admin_login(c, email="plain@example.com", secret="whatever-word"))
        msgs = {r.json()["error"]["message"] for r in wrong}
        assert [r.status_code for r in wrong] == [401, 401, 401, 401]
        assert msgs == {"Incorrect email, password or secret word."}  # same message for every failure
        assert c.get("/api/v1/admin/overview").status_code == 403  # only a plain-user session exists
        ok = _admin_login(c)
        assert ok.status_code == 200
        assert ok.json()["role"] == "admin"
        assert "secret" not in ok.text.lower()
        assert "hash" not in ok.text.lower()
        assert c.get("/api/v1/admin/overview").status_code == 200


@pytest.mark.tc("API-AUTH-012")
def test_secret_word_ignores_surrounding_spaces_but_not_case(admin):
    with _client() as c:
        assert _admin_login(c, secret="  boss-secret-1  ").status_code == 200
    with _client() as c:
        assert _admin_login(c, secret="BOSS-SECRET-1").status_code == 401


@pytest.mark.tc("API-AUTH-013", "SEC-AUTHN-005")
def test_normal_sign_in_is_not_enough_for_an_admin(admin):
    with _client() as c:
        assert c.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": PW}).status_code == 200
        assert c.get("/api/v1/users/me").json()["role"] == "admin"
        for path in [
            "/api/v1/admin/overview",
            "/api/v1/admin/users",
            "/api/v1/admin/activity",
            "/api/v1/admin/export/users.csv",
        ]:
            r = c.get(path)
            assert r.status_code == 403, path
            assert r.json()["error"]["message"] == "Admin sign-in required.", path
        assert c.patch("/api/v1/admin/users/1", json={"role": "user"}).status_code == 403
        assert _admin_login(c).status_code == 200
        assert c.get("/api/v1/admin/overview").status_code == 200


@pytest.mark.tc("SEC-AUTHN-005")
def test_admin_without_a_secret_word_cannot_use_the_admin_area():
    with _client() as c:
        c.post("/api/v1/auth/signup", json={"email": "nosecret@example.com", "password": PW, "display_name": "N"})
        assert c.get("/api/v1/users/me").json()["role"] == "admin"  # listed without a word
        assert _admin_login(c, "nosecret@example.com", "anything-here").status_code == 401
        assert c.get("/api/v1/admin/overview").status_code == 403


@pytest.mark.tc("SEC-LOG-002")
def test_failed_and_successful_admin_sign_ins_are_logged(admin):
    with _client() as c:
        _admin_login(c, secret="wrong-secret-9")
        _admin_login(c)
    ev = admin.get("/api/v1/admin/activity?group=admin&per_page=100").json()["items"]
    types = [e["event_type"] for e in ev]
    assert "admin_login_failed" in types
    assert "admin_login" in types
    assert "wrong-secret-9" not in str(ev)


@pytest.mark.tc("REG-011")
def test_suspended_admin_cannot_sign_in_on_the_admin_page(admin):
    with _client() as second:
        _verified_admin(second, SECOND_EMAIL, SECOND_SECRET, "Second")
        second_id = second.get("/api/v1/users/me").json()["id"]
        assert admin.patch(f"/api/v1/admin/users/{second_id}", json={"is_active": False}).status_code == 200
        assert second.get("/api/v1/admin/overview").status_code == 403  # the open session is refused at once
    with _client() as c:
        assert _admin_login(c, SECOND_EMAIL, "wrong-secret-9").status_code == 401  # still no hint
        r = _admin_login(c, SECOND_EMAIL, SECOND_SECRET)
        assert r.status_code == 403
        assert "suspended" in r.json()["error"]["message"]
    assert admin.patch(f"/api/v1/admin/users/{second_id}", json={"is_active": True}).status_code == 200
    with _client() as c:
        assert _admin_login(c, SECOND_EMAIL, SECOND_SECRET).status_code == 200


@pytest.mark.tc("SEC-AUTHN-005")
def test_demoted_admin_loses_the_secret_word(admin):
    with _client() as second:
        _verified_admin(second, SECOND_EMAIL, SECOND_SECRET, "Second")
        second_id = second.get("/api/v1/users/me").json()["id"]
        assert admin.patch(f"/api/v1/admin/users/{second_id}", json={"role": "user"}).json()["role"] == "user"
        assert second.get("/api/v1/admin/overview").status_code == 403
        assert admin.patch(f"/api/v1/admin/users/{second_id}", json={"role": "admin"}).status_code == 200
    # promoted again, but the old word is gone until the server owner sets one
    detail = admin.get(f"/api/v1/admin/users/{second_id}").json()
    assert detail["role"] == "admin"
    assert detail["has_secret_word"] is False
    assert admin.patch(f"/api/v1/admin/users/{second_id}", json={"role": "user"}).status_code == 200


@pytest.mark.tc("API-AUTH-015")
def test_role_is_in_users_me(admin, member):
    assert admin.get("/api/v1/users/me").json()["role"] == "admin"
    assert member.get("/api/v1/users/me").json()["role"] == "user"


@pytest.mark.tc("SEC-AUTHZ-003")
def test_user_cannot_make_themselves_admin(member):
    assert member.patch("/api/v1/users/me", json={"role": "admin", "is_active": True}).status_code == 200
    assert member.get("/api/v1/users/me").json()["role"] == "user"
    assert member.get("/api/v1/admin/overview").status_code == 403


@pytest.mark.tc("SEC-AUTHZ-003")
def test_signup_cannot_choose_a_role():
    with _client() as c:
        r = c.post(
            "/api/v1/auth/signup",
            json={"email": "sneaky@example.com", "password": PW, "display_name": "S", "role": "admin"},
        )
        assert r.status_code == 201
        assert r.json()["role"] == "user"


@pytest.mark.tc("API-ADMIN-004")
def test_overview_shape(admin, member):
    r = admin.get("/api/v1/admin/overview?period=7d")
    assert r.status_code == 200
    body = r.json()
    assert len(body["signups_per_day"]) == 7
    assert len(body["active_per_day"]) == 7
    assert body["total_users"]["value"] >= 2
    assert body["new_signups"]["value"] >= 2
    assert body["ads_created"]["value"] == 0
    assert body["top_users"]
    assert admin.get("/api/v1/admin/overview?period=today").json()["start"] == body["end"]


@pytest.mark.tc("API-ADMIN-004")
def test_overview_custom_range_validation(admin):
    assert admin.get("/api/v1/admin/overview?period=custom").status_code == 422
    assert admin.get("/api/v1/admin/overview?period=custom&start=2026-02-01&end=2026-01-01").status_code == 422
    assert admin.get("/api/v1/admin/overview?period=custom&start=2026-01-01&end=2026-01-10").status_code == 200
    assert admin.get("/api/v1/admin/overview?period=forever").status_code == 422


@pytest.mark.tc("API-ADMIN-001")
def test_users_list_search_filter_sort_paging(admin, member):
    r = admin.get("/api/v1/admin/users?q=mina member").json()
    assert r["total"] >= 1
    assert r["items"][0]["display_name"] == "Mina Member"
    row = r["items"][0]
    assert row["brands"] == 1
    assert row["products"] == 1
    assert row["sign_ins"] == 0
    assert "password_hash" not in row
    assert admin.get("/api/v1/admin/users?status=suspended&q=mina").json()["total"] == 0
    assert admin.get("/api/v1/admin/users?role=admin").json()["total"] >= 1
    assert admin.get("/api/v1/admin/users?q=%25").json()["total"] == 0  # % is not a wildcard
    for sort in ["joined", "last_active", "name", "email", "sign_ins", "brands", "products"]:
        for d in ["asc", "desc"]:
            assert admin.get(f"/api/v1/admin/users?sort={sort}&direction={d}").status_code == 200
    assert admin.get("/api/v1/admin/users?sort=password_hash").status_code == 422
    assert admin.get("/api/v1/admin/users?per_page=1").json()["per_page"] == 1
    assert admin.get("/api/v1/admin/users?per_page=1000").status_code == 422
    assert admin.get("/api/v1/admin/users?page=0").status_code == 422


@pytest.mark.tc("API-ADMIN-005")
def test_user_detail_and_unknown_user(admin, member):
    uid = member.user["id"]
    d = admin.get(f"/api/v1/admin/users/{uid}").json()
    assert d["email"] == member.user["email"]
    assert "password_hash" not in d
    types = [e["event_type"] for e in d["recent_events"]]
    assert "signup" in types
    assert "brand_created" in types
    assert "product_created" in types
    assert admin.get("/api/v1/admin/users/999999").status_code == 404


@pytest.mark.tc("SEC-LOG-002")
def test_actions_are_logged(admin, member):
    member.patch("/api/v1/users/me", json={"phone": "01711000009"})
    member.post("/api/v1/auth/logout")
    with _client() as c:
        c.post("/api/v1/auth/login", json={"email": member.user["email"], "password": "wrong-Pass-1"})
        c.post("/api/v1/auth/login", json={"email": member.user["email"], "password": PW})
    ev = admin.get(f"/api/v1/admin/activity?user_id={member.user['id']}&per_page=100").json()["items"]
    types = {e["event_type"] for e in ev}
    assert {"signup", "profile_updated", "logout", "login_failed", "login"} <= types
    assert any(e["detail"] == "phone" for e in ev if e["event_type"] == "profile_updated")
    assert all(e["user"]["id"] == member.user["id"] for e in ev)


@pytest.mark.tc("SEC-LOG-001", "SEC-LOG-002")
def test_failed_login_for_unknown_email_is_logged_without_the_email(admin):
    with _client() as c:
        c.post("/api/v1/auth/login", json={"email": "nobody-here@example.com", "password": "whatever-1"})
    ev = admin.get("/api/v1/admin/activity?event_type=login_failed&per_page=100").json()["items"]
    assert any(e["user"] is None for e in ev)
    assert "nobody-here" not in str(ev)


@pytest.mark.tc("API-ADMIN-004")
def test_activity_filters(admin, member):
    assert admin.get("/api/v1/admin/activity?group=content").json()["items"]
    assert all(
        e["event_type"].startswith(("brand", "product"))
        for e in admin.get("/api/v1/admin/activity?group=content&per_page=100").json()["items"]
    )
    assert admin.get("/api/v1/admin/activity?event_type=nonsense").status_code == 422
    assert admin.get("/api/v1/admin/activity?period=today").status_code == 200
    assert admin.get("/api/v1/admin/activity?period=custom").status_code == 422


@pytest.mark.tc("REG-011")
def test_suspend_blocks_login_ends_sessions_and_can_be_undone(admin, member):
    uid = member.user["id"]
    assert member.get("/api/v1/users/me").status_code == 200
    r = admin.patch(f"/api/v1/admin/users/{uid}", json={"is_active": False})
    assert r.status_code == 200
    assert r.json()["is_active"] is False
    refused = member.get("/api/v1/users/me")
    assert refused.status_code == 403  # the open session is refused at once, and says why
    assert "suspended" in refused.json()["error"]["message"]
    with _client() as c:
        wrong = c.post("/api/v1/auth/login", json={"email": member.user["email"], "password": "wrong-Pass-1"})
        assert wrong.status_code == 401  # does not reveal the account is suspended
        blocked = c.post("/api/v1/auth/login", json={"email": member.user["email"], "password": PW})
        assert blocked.status_code == 403
        assert "suspended" in blocked.json()["error"]["message"]
    assert admin.patch(f"/api/v1/admin/users/{uid}", json={"is_active": True}).json()["is_active"] is True
    assert member.get("/api/v1/users/me").status_code == 401  # reactivation does not revive the old session
    with _client() as c:
        assert c.post("/api/v1/auth/login", json={"email": member.user["email"], "password": PW}).status_code == 200
    types = {e["event_type"] for e in admin.get(f"/api/v1/admin/activity?user_id={uid}&per_page=100").json()["items"]}
    assert {"admin_suspended", "admin_reactivated", "login_blocked"} <= types


@pytest.mark.tc("SEC-AUTHN-005")
def test_promote_and_demote(admin, member):
    uid = member.user["id"]
    assert admin.patch(f"/api/v1/admin/users/{uid}", json={"role": "admin"}).json()["role"] == "admin"
    # a new admin has no secret word yet, so the admin area stays closed to them
    assert member.get("/api/v1/admin/overview").status_code == 403
    assert admin.get(f"/api/v1/admin/users/{uid}").json()["has_secret_word"] is False
    assert admin.patch(f"/api/v1/admin/users/{uid}", json={"role": "user"}).json()["role"] == "user"
    assert member.get("/api/v1/admin/overview").status_code == 403


@pytest.mark.tc("API-ADMIN-002")
def test_safeguards(admin):
    me = admin.get("/api/v1/users/me").json()["id"]
    assert admin.patch(f"/api/v1/admin/users/{me}", json={"is_active": False}).status_code == 409
    assert admin.patch(f"/api/v1/admin/users/{me}", json={"role": "user"}).status_code == 409
    assert admin.patch(f"/api/v1/admin/users/{me}", json={}).status_code == 422
    assert admin.patch("/api/v1/admin/users/999999", json={"role": "admin"}).status_code == 404
    assert admin.patch(f"/api/v1/admin/users/{me}", json={"role": "owner"}).status_code == 422


@pytest.mark.tc("SEC-SESS-004", "SEC-LOG-002")
def test_sign_out_everywhere(admin, member):
    uid = member.user["id"]
    assert admin.post(f"/api/v1/admin/users/{uid}/sign-out").status_code == 204
    assert member.get("/api/v1/users/me").status_code == 401
    ev = admin.get(f"/api/v1/admin/activity?event_type=admin_signed_out_user&user_id={uid}").json()["items"]
    assert ev
    assert ev[0]["actor"]["email"] == ADMIN_EMAIL


@pytest.mark.tc("API-ADMIN-003", "SEC-INJ-003")
def test_csv_exports(admin):
    with _client() as c:
        _signup(c, "csv-evil@example.com", '=HYPERLINK("http://x")')
    r = admin.get("/api/v1/admin/export/users.csv")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    text = r.content.decode("utf-8-sig")
    assert text.splitlines()[0].startswith("id,name,email")
    assert "'=HYPERLINK" in text
    assert ",=HYPERLINK" not in text
    assert "password" not in text.lower()
    a = admin.get("/api/v1/admin/export/activity.csv?period=30d")
    assert a.status_code == 200
    assert "signup" in a.text


@pytest.mark.tc("API-AUTH-012")
def test_admin_sees_what_a_user_made_and_nobody_else_does(admin, member):
    uid = member.user["id"]
    content = admin.get(f"/api/v1/admin/users/{uid}/content")
    assert content.status_code == 200, content.text
    body = content.json()
    assert [p["name"] for p in body["products"]] == ["Thing"]
    assert len(body["brands"]) == 1
    assert body["products"][0]["brand_name"] == body["brands"][0]["name"]
    assert (body["brand_total"], body["product_total"], body["ad_total"]) == (1, 1, 0)
    assert admin.get("/api/v1/admin/users/999999/content").status_code == 404
    assert admin.get("/api/v1/admin/ads/999999/image").status_code == 404
    assert member.get(f"/api/v1/admin/users/{uid}/content").status_code == 403
    assert member.get("/api/v1/admin/ads/1/image").status_code == 403


@pytest.mark.tc("API-ADMIN-001")
def test_users_list_counts_each_users_ads_and_sorts_by_them(admin, member, monkeypatch):
    uid = member.user["id"]
    _make_ad(member, monkeypatch)
    rows = admin.get("/api/v1/admin/users?sort=ads&direction=desc&per_page=100").json()["items"]
    mine = next(r for r in rows if r["id"] == uid)
    assert mine["ads"] == 1
    assert rows[0]["ads"] >= 1  # most ads first
    assert admin.get(f"/api/v1/admin/users/{uid}").json()["ads"] == 1
    usage = {u["event_type"]: u["count"] for u in admin.get(f"/api/v1/admin/users/{uid}").json()["usage"]}
    assert usage.get("ad_created") == 1
    assert usage.get("brand_created") == 1
    csv = admin.get("/api/v1/admin/export/users.csv").content.decode("utf-8-sig")
    assert ",ads,suspended_at" in csv.splitlines()[0]


@pytest.mark.tc("REG-011")
def test_suspension_keeps_the_admins_note_and_reactivation_clears_it(admin, member):
    uid = member.user["id"]
    r = admin.patch(f"/api/v1/admin/users/{uid}", json={"is_active": False, "reason": "Spam ads (ToS 4.2)"})
    assert r.status_code == 200, r.text
    assert r.json()["suspended_at"]
    detail = admin.get(f"/api/v1/admin/users/{uid}").json()
    assert detail["suspended_reason"] == "Spam ads (ToS 4.2)"
    assert "Spam ads" not in str(member.get("/api/v1/users/me").json()["error"])  # the note stays with admins
    ev = admin.get(f"/api/v1/admin/activity?event_type=admin_suspended&user_id={uid}").json()["items"]
    assert ev[0]["detail"] == "Spam ads (ToS 4.2)"
    assert admin.patch(f"/api/v1/admin/users/{uid}", json={"reason": "only a note"}).status_code == 422
    assert admin.patch(f"/api/v1/admin/users/{uid}", json={"is_active": False, "reason": "x" * 301}).status_code == 422
    back = admin.patch(f"/api/v1/admin/users/{uid}", json={"is_active": True}).json()
    assert back["suspended_at"] is None
    assert admin.get(f"/api/v1/admin/users/{uid}").json()["suspended_reason"] is None


@pytest.mark.tc("API-ADMIN-001")
def test_analytics_counts_accounts_ads_engagement_and_hours(admin, member, monkeypatch):
    _make_ad(member, monkeypatch)
    r = admin.get("/api/v1/admin/analytics?period=7d")
    assert r.status_code == 200, r.text
    a = r.json()
    assert a["total_users"] >= 2
    assert a["total_users"] == a["active_accounts"] + a["suspended_accounts"]
    assert a["admins"] >= 1
    assert a["total_ads"] >= 1
    assert a["ads_in_period"] >= 1
    assert a["creators"] >= 1
    assert a["users_without_ads"] == a["total_users"] - a["creators"]
    assert a["dau"] >= 1
    assert a["wau"] >= a["dau"]
    assert a["mau"] >= a["wau"]
    assert len(a["ads_per_day"]) == 7
    assert sum(d["count"] for d in a["ads_per_day"]) == a["ads_in_period"]
    assert len(a["by_hour"]) == 24
    assert sum(h["count"] for h in a["by_hour"]) > 0
    use = {f["event_type"]: f["count"] for f in a["feature_use"]}
    assert use["ad_created"] >= 1
    assert use["product_created"] >= 1
    assert any(c["user"]["id"] == member.user["id"] for c in a["top_creators"])
    lv = a["levels"]
    assert lv["power"] + lv["regular"] + lv["signed_in_only"] + lv["inactive"] <= a["total_users"]
    assert admin.get("/api/v1/admin/analytics?period=custom").status_code == 422
    assert member.get("/api/v1/admin/analytics").status_code == 403


@pytest.mark.tc("API-NOTIF-001", "API-NOTIF-003")
def test_an_admin_message_reaches_one_user_or_everyone_and_the_bell_reads_it(admin, member):
    mine = member.user["id"]
    one = admin.post("/api/v1/admin/notifications", json={"user_id": mine, "title": "Hello", "body": "Just you"})
    assert one.status_code == 201, one.text
    assert one.json() == {"sent": 1}
    bell = member.get("/api/v1/notifications").json()
    assert bell["unread"] >= 1
    first = next(n for n in bell["items"] if n["title"] == "Hello")
    assert first["body"] == "Just you"
    assert first["read"] is False

    assert member.post(f"/api/v1/notifications/{first['id']}/read").status_code == 204
    after = member.get("/api/v1/notifications").json()
    assert next(n for n in after["items"] if n["id"] == first["id"])["read"] is True
    everyone = admin.post("/api/v1/admin/notifications", json={"title": "To all"})
    assert everyone.status_code == 201, everyone.text
    assert everyone.json()["sent"] >= 2  # the admin and this member
    titles = [n["title"] for n in member.get("/api/v1/notifications").json()["items"]]
    assert titles.index("To all") < titles.index("Hello")  # newest first
    assert member.post("/api/v1/notifications/read-all").status_code == 204
    assert member.get("/api/v1/notifications").json()["unread"] == 0
    assert any("To all" in line["detail"] for line in admin.get("/api/v1/admin/notifications/sent").json()["items"])


@pytest.mark.tc("API-NOTIF-003", "API-NOTIF-002")
def test_only_admins_send_messages_and_nobody_reads_someone_elses(admin, member):
    assert member.post("/api/v1/admin/notifications", json={"title": "x"}).status_code == 403
    assert admin.post("/api/v1/admin/notifications", json={"user_id": 999999, "title": "x"}).status_code == 404
    assert admin.post("/api/v1/admin/notifications", json={"title": ""}).status_code == 422
    admin.post("/api/v1/admin/notifications", json={"user_id": member.user["id"], "title": "Private"})
    mine = next(n for n in member.get("/api/v1/notifications").json()["items"] if n["title"] == "Private")
    assert admin.post(f"/api/v1/notifications/{mine['id']}/read").status_code == 404


@pytest.mark.tc("API-NOTIF-004")
def test_admins_are_told_about_a_new_sign_up(admin):
    with _client() as c:
        _signup(c, f"new{uuid.uuid4().hex[:10]}@example.com", "Newcomer Nia")
    titles = [n["title"] for n in admin.get("/api/v1/notifications").json()["items"]]
    assert "New sign-up" in titles


@pytest.mark.tc("API-REPORT-001")
def test_a_problem_report_reaches_the_admin_who_answers_and_the_person_is_told(admin, member):
    sent = member.post("/api/v1/reports", json={"message": "The Download button does nothing.", "page": "create"})
    assert sent.status_code == 201, sent.text

    titles = [n["title"] for n in admin.get("/api/v1/notifications").json()["items"]]
    assert "New problem report" in titles

    listing = admin.get("/api/v1/admin/reports").json()
    mine = next(r for r in listing["items"] if r["message"].startswith("The Download"))
    assert mine["status"] == "open"
    assert mine["email"] == member.user["email"]
    assert listing["open"] >= 1

    closed = admin.post(f"/api/v1/admin/reports/{mine['id']}/resolve", json={"reply": "Fixed, please try again."})
    assert closed.status_code == 200, closed.text
    assert closed.json()["status"] == "resolved"
    assert all(r["id"] != mine["id"] for r in admin.get("/api/v1/admin/reports").json()["items"])
    assert any(r["id"] == mine["id"] for r in admin.get("/api/v1/admin/reports?status=resolved").json()["items"])
    told = member.get("/api/v1/notifications").json()["items"]
    assert any(n["body"] == "Fixed, please try again." for n in told)


@pytest.mark.tc("API-REPORT-002")
def test_reports_are_for_signed_in_people_and_only_admins_read_them(admin, member):
    assert member.get("/api/v1/admin/reports").status_code == 403
    assert member.post("/api/v1/admin/reports/1/resolve", json={}).status_code == 403
    assert admin.post("/api/v1/admin/reports/999999/resolve", json={}).status_code == 404
    assert member.post("/api/v1/reports", json={"message": "hi"}).status_code == 422  # too short
    with _client() as anonymous:
        assert anonymous.post("/api/v1/reports", json={"message": "No account here"}).status_code == 401


def _new_member(name="Second Member"):
    c = _client()
    c.__enter__()
    tag = uuid.uuid4().hex[:12]
    c.user = _signup(c, f"s{tag}@example.com", name)
    b = c.post("/api/v1/brands", json={"name": f"B{tag}"}).json()
    c.post("/api/v1/products", json={"brand_id": b["id"], "name": "Thing", "price": "10"})
    return c


@pytest.mark.tc("API-ADMIN-001")
def test_a_person_can_download_a_backup_of_their_own_data(member, monkeypatch):
    import io
    import json
    import zipfile

    _make_ad(member, monkeypatch)
    res = member.get("/api/v1/users/me/export")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"] == "application/zip"
    assert "attachment" in res.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(res.content)) as zf:
        names = zf.namelist()
        doc = json.loads(zf.read("adbanao-backup.json"))
        assert doc["format"] == "adbanao-backup"
        assert [b["name"] for b in doc["brands"]] == [doc["brands"][0]["name"]]
        assert len(doc["products"]) == 1
        assert len(doc["ads"]) == 1
        assert doc["ads"][0]["rendered_image_key"] in {n.removeprefix("files/") for n in names}
        assert doc["products"][0]["image_key"] in {n.removeprefix("files/") for n in names}
        text = zf.read("adbanao-backup.json").decode()
        assert "password" not in text
        assert member.user["email"] not in text
    with _client() as anonymous:
        assert anonymous.get("/api/v1/users/me/export").status_code == 401


def _backup_keys(client):
    """The stored pictures a person's backup holds."""
    import io
    import zipfile

    with zipfile.ZipFile(io.BytesIO(client.get("/api/v1/users/me/export").content)) as zf:
        return {n.removeprefix("files/") for n in zf.namelist() if n.startswith("files/")}


@pytest.mark.tc("API-ADMIN-001")
def test_deleting_your_account_removes_everything_but_keeps_pictures_others_still_use(admin, member, monkeypatch):
    import io

    from PIL import Image

    uid = member.user["id"]
    _make_ad(member, monkeypatch)
    other = _new_member()
    _make_ad(other, monkeypatch)  # the same photo and ad, so the same stored files
    unique = Image.new("RGB", (800, 800), (uuid.uuid4().int % 256, 10, 200))
    buf = io.BytesIO()
    unique.save(buf, "JPEG")
    pid = member.post(
        "/api/v1/products", json={"brand_id": member.get("/api/v1/brands").json()["items"][0]["id"], "name": "Own"}
    ).json()["id"]
    assert (
        member.post(
            f"/api/v1/products/{pid}/image", files={"file": ("u.jpg", buf.getvalue(), "image/jpeg")}
        ).status_code
        == 200
    )
    mine, theirs = _backup_keys(member), _backup_keys(other)
    only_mine = mine - theirs
    shared = mine & theirs
    assert only_mine
    assert shared

    assert member.post("/api/v1/users/me/delete", json={"password": "wrong-password-1"}).status_code == 400
    assert member.get("/api/v1/users/me").status_code == 200  # nothing happened

    gone = member.post("/api/v1/users/me/delete", json={"password": PW})
    assert gone.status_code == 204, gone.text
    assert member.get("/api/v1/users/me").status_code == 401  # the cookie was cleared and the session is gone
    assert admin.get(f"/api/v1/admin/users/{uid}").status_code == 404
    with _client() as c:
        assert c.post("/api/v1/auth/login", json={"email": member.user["email"], "password": PW}).status_code == 401
    storage = app.state.resources.storage
    assert not any(storage.exists(k) for k in only_mine)
    assert all(storage.exists(k) for k in shared)
    assert _backup_keys(other) == theirs  # the other person lost nothing

    log = admin.get("/api/v1/admin/activity?event_type=account_deleted").json()
    assert any(e["detail"] == "an account was deleted" for e in log["items"])
    assert member.user["email"] not in str(log)
    other.__exit__(None, None, None)


@pytest.mark.tc("API-ADMIN-001")
def test_a_backup_can_be_restored_into_another_account(member, monkeypatch):
    import io
    import json
    import zipfile

    _make_ad(member, monkeypatch)
    backup = member.get("/api/v1/users/me/export").content
    other = _new_member("Restorer")
    before = len(other.get("/api/v1/brands").json()["items"])
    try:
        res = other.post("/api/v1/users/me/import", files={"file": ("b.zip", backup, "application/zip")})
        assert res.status_code == 200, res.text
        assert res.json() == {"brands": 1, "products": 1, "ads": 1}
        assert len(other.get("/api/v1/brands").json()["items"]) == before + 1  # added, nothing replaced
        assert _backup_keys(member) <= _backup_keys(other)  # the pictures came back with the same names
        doc = json.loads(
            zipfile.ZipFile(io.BytesIO(other.get("/api/v1/users/me/export").content)).read("adbanao-backup.json")
        )
        assert {a["status"] for a in doc["ads"]} == {"draft"}  # restored ads are checked again before use
        assert len(doc["ads"]) == 1

        for bad in (b"not a zip", b""):
            r = other.post("/api/v1/users/me/import", files={"file": ("b.zip", bad, "application/zip")})
            assert r.status_code == 400
        wrong = io.BytesIO()
        with zipfile.ZipFile(wrong, "w") as zf:
            zf.writestr("adbanao-backup.json", json.dumps({"format": "something-else", "version": 1}))
        r = other.post("/api/v1/users/me/import", files={"file": ("b.zip", wrong.getvalue(), "application/zip")})
        assert r.status_code == 400

        fake = io.BytesIO()  # a picture whose bytes do not match its name is left out, not stored
        with zipfile.ZipFile(fake, "w") as zf:
            zf.writestr(
                "adbanao-backup.json",
                json.dumps(
                    {
                        "format": "adbanao-backup",
                        "version": 1,
                        "brands": [{"id": 1, "name": "Fake", "logo_key": "brands/" + "a" * 64 + ".png"}],
                    }
                ),
            )
            zf.writestr("files/brands/" + "a" * 64 + ".png", b"not an image")
        r = other.post("/api/v1/users/me/import", files={"file": ("b.zip", fake.getvalue(), "application/zip")})
        assert r.status_code == 200
        assert r.json()["brands"] == 1
        fakes = [b for b in other.get("/api/v1/brands").json()["items"] if b["name"] == "Fake"]
        assert fakes
        assert not fakes[0].get("logo_path")
        with _client() as anonymous:
            assert anonymous.post("/api/v1/users/me/import", files={"file": ("b.zip", backup)}).status_code == 401
    finally:
        other.__exit__(None, None, None)
