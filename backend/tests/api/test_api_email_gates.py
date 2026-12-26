"""What a person may do before the address is confirmed, and where emailed links lead (REG-038, REG-039; P3-14)."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select, update

from app.core.config import get_settings
from app.db.models import Brand, User
from tests.api.conftest import photo_bytes

SITE = "https://app.adbanao.example"
FORGED = {"Host": "evil.example"}


@pytest.fixture
def online(monkeypatch):
    """The settings of the live site: its own address is known."""
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("FRONTEND_ORIGIN", SITE)
    get_settings.cache_clear()
    yield
    monkeypatch.undo()
    get_settings.cache_clear()


def _links(messages):
    return [word for message in messages for word in message["text"].split() if word.startswith("http")]


@pytest.mark.tc("REG-038", "API-EMAIL-010")
def test_a_reset_link_leads_to_the_site_whatever_host_the_request_names(user_a, anonymous, mail_sink, online):
    answer = anonymous.post("/api/v1/auth/password/forgot", json={"email": user_a.email}, headers=FORGED)

    links = _links(mail_sink.messages(user_a.email))
    assert answer.status_code == 202
    assert len(links) == 1
    assert links[0].startswith(f"{SITE}/next/reset?token=")


@pytest.mark.tc("REG-038", "API-EMAIL-003")
def test_a_confirmation_link_leads_to_the_site_whatever_host_the_request_names(user_a, mail_sink, online):
    answer = user_a.client.post("/api/v1/auth/email/send", headers=FORGED)

    links = _links(mail_sink.messages(user_a.email))
    assert answer.status_code == 204
    assert len(links) == 1
    assert links[0].startswith(f"{SITE}/api/v1/auth/email/verify-link?token=")


def _backup(seller):
    return {"file": ("backup.zip", seller.client.get("/api/v1/users/me/export").content, "application/zip")}


def _confirm(db_session, moment):
    db_session.execute(update(User).values(email_verified_at=moment))
    db_session.commit()
    db_session.expire_all()


def _photo():
    return {"file": ("p.jpg", photo_bytes(), "image/jpeg")}


def _requests(seller, ad_id):
    product, brand = f"/api/v1/products/{seller.product['id']}", f"/api/v1/brands/{seller.brand['id']}"
    return {
        "product photo": lambda: seller.client.post(f"{product}/image", files=_photo()),
        "brand logo": lambda: seller.client.post(f"{brand}/logo", files=_photo()),
        "ad words": lambda: seller.client.post(f"{product}/generate-copy", json={}),
        "rewrite": lambda: seller.client.post(f"/api/v1/ads/{ad_id}/rewrite", json={"field": "headline"}),
        "background": lambda: seller.client.post(f"/api/v1/ads/{ad_id}/ai-background", json={"mood": "festive"}),
        "backup import": lambda: seller.client.post("/api/v1/users/me/import", files=_backup(seller)),
    }


@pytest.mark.tc("REG-039", "API-EMAIL-004")
def test_nothing_is_made_and_no_ai_is_asked_before_the_address_is_confirmed(user_a, mail_sink, db_session):
    """The account is from before email was set up, so it has things of its own but no confirmed address."""
    _confirm(db_session, datetime.now(UTC))
    ad = user_a.client.post(f"/api/v1/products/{user_a.product['id']}/ads", json={})
    _confirm(db_session, None)
    brands = select(func.count()).select_from(Brand)

    answers = {name: ask() for name, ask in _requests(user_a, ad.json()["id"]).items()}

    assert {name: answer.status_code for name, answer in answers.items()} == dict.fromkeys(answers, 403)
    assert all("Confirm your email first" in answer.json()["error"]["message"] for answer in answers.values())
    assert db_session.scalar(brands) == 1

    _confirm(db_session, datetime.now(UTC))
    answers = {name: ask() for name, ask in _requests(user_a, ad.json()["id"]).items()}
    assert 403 not in {answer.status_code for answer in answers.values()}
    assert db_session.scalar(brands) == 2  # the import worked
