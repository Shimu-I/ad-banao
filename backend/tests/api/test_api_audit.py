"""What requests leave in the audit log and in the events of an ad (SEC-LOG-002, IT-UOW-002; P3-10, ADR 0033)."""

import pytest
from sqlalchemy import select

from app.db.models import Ad, AdEvent, AdVersion, AuditEvent, Brand, Product, User
from app.providers import backgrounds
from tests.api.conftest import PASSWORD, photo_bytes

REQUEST = "audit-test-0001"


def _lines(session, action):
    return session.scalars(select(AuditEvent).where(AuditEvent.action == action).order_by(AuditEvent.id)).all()


def _me(session, client):
    return session.get(User, client.get("/api/v1/users/me").json()["id"])


@pytest.mark.tc("SEC-LOG-002")
def test_security_events_name_the_actor_and_the_request(admin, user_a, new_client, db_session):
    boss, seller = _me(db_session, admin), _me(db_session, user_a.client)
    seller_id, email = seller.id, seller.email
    header = {"X-Request-ID": REQUEST}
    guest, login = new_client(), "/api/v1/auth/login"
    guest.post(login, json={"email": email, "password": "wrong-Pass-1"}, headers=header)
    guest.post(login, json={"email": email, "password": PASSWORD}, headers=header)
    change = {"current_password": PASSWORD, "new_password": "blue-River-43"}
    assert guest.post("/api/v1/users/me/password", json=change, headers=header).status_code in (200, 204)
    account = f"/api/v1/admin/users/{seller_id}"
    for body in ({"role": "admin"}, {"role": "user"}, {"is_active": False}):
        answer = admin.patch(account, json=body, headers=header)
        assert answer.status_code == 200, answer.text

    subject = ("user", db_session.get(User, seller_id).public_id)
    for action, actor in (
        ("login_failed", seller_id),
        ("login", seller_id),
        ("password_changed", seller_id),
        ("admin_role_changed", boss.id),
        ("admin_suspended", boss.id),
    ):
        line = _lines(db_session, action)[-1]
        found = (line.actor_user_id, line.request_id, (line.subject_type, line.subject_public_id))
        assert found == (actor, REQUEST, subject), action


@pytest.mark.tc("SEC-LOG-002")
def test_lines_about_content_name_the_thing_and_its_workspace(user_a, db_session):
    client = user_a.client
    client.patch(f"/api/v1/brands/{user_a.brand['id']}", json={"tone_notes": "warm"})
    client.post(f"/api/v1/products/{user_a.product['id']}/generate-copy", json={})
    ad = db_session.get(Ad, client.post(f"/api/v1/products/{user_a.product['id']}/ads", json={}).json()["id"])
    brand, product = db_session.get(Brand, user_a.brand["id"]), db_session.get(Product, user_a.product["id"])

    for action, kind, thing in (
        ("brand_created", "brand", brand),
        ("brand_updated", "brand", brand),
        ("product_created", "product", product),
        ("copy_generated", "product", product),
        ("ad_created", "ad", ad),
    ):
        line = _lines(db_session, action)[-1]
        found = (line.subject_type, line.subject_public_id, line.workspace_id)
        assert found == (kind, thing.public_id, ad.workspace_id), action


@pytest.mark.tc("IT-UOW-002")
def test_every_step_of_an_ad_is_an_event_of_the_version_it_happened_to(
    user_a,
    db_session,
    monkeypatch,
):
    client = user_a.client
    monkeypatch.setattr(backgrounds, "available", lambda settings: True)
    monkeypatch.setattr(backgrounds, "generate", lambda settings, prompt: photo_bytes())
    ad_id = client.post(f"/api/v1/products/{user_a.product['id']}/ads", json={}).json()["id"]
    ad = f"/api/v1/ads/{ad_id}"
    for response in (
        client.patch(ad, json={"headline": "Fresh oil"}),
        client.post(f"{ad}/ai-background", json={"mood": "festive"}),
        client.post(f"{ad}/versions/2/revert"),
        client.post(f"{ad}/verify"),
        client.post(f"{ad}/approve"),
        client.get(f"{ad}/download"),
    ):
        assert response.status_code == 200, response.text

    rows = db_session.scalars(select(AdEvent).where(AdEvent.ad_id == ad_id).order_by(AdEvent.id)).all()
    numbers = db_session.execute(select(AdVersion.id, AdVersion.version_no).where(AdVersion.ad_id == ad_id))
    versions = dict(numbers.tuples().all())
    assert [(row.event, versions[row.ad_version_id], row.facts) for row in rows] == [
        ("created", 1, {"copy_source": "basic"}),
        ("edited", 2, {}),
        ("background_painted", 3, {"mood": "festive"}),
        ("reverted", 4, {"to_version": 2}),
        ("checked", 4, {"result": "verified"}),
        ("approved", 4, {}),
        ("downloaded", 4, {}),
    ]
    assert {row.created_by for row in rows} == {_me(db_session, client).id}
