"""The daily AI allowance and the limit per address (docs/testing: SEC-RATE-001; P3-09)."""

import io

import pytest
from PIL import Image

from app.api.v1.limits import get_rate_limiter
from app.core.config import get_settings
from app.providers import backgrounds
from tests.api.conftest import make_seller

MOOD = {"mood": "festive"}


@pytest.fixture
def painted(monkeypatch):
    """A picture service that always answers; returns the prompts it got."""
    buffer = io.BytesIO()
    Image.new("RGB", (1024, 1024), (200, 30, 120)).save(buffer, "JPEG")
    prompts = []
    monkeypatch.setattr(backgrounds, "available", lambda settings: True)
    monkeypatch.setattr(backgrounds, "generate", lambda settings, prompt: prompts.append(prompt) or buffer.getvalue())
    return prompts


def _ad(seller):
    return seller.client.post(f"/api/v1/products/{seller.product['id']}/ads", json={}).json()["id"]


@pytest.mark.tc("SEC-RATE-001")
def test_a_used_up_allowance_is_refused_without_asking_the_ai(user_a, user_b, painted, clock):
    limit = get_settings().ai_background_daily_limit
    paint = f"/api/v1/ads/{_ad(user_a)}/ai-background"
    assert [user_a.client.post(paint, json=MOOD).status_code for _ in range(limit)] == [200] * limit

    refused = user_a.client.post(paint, json=MOOD)

    assert refused.status_code == 429
    assert "today" in refused.json()["error"]["message"]
    assert 0 < int(refused.headers["Retry-After"]) <= 24 * 3600
    assert len(painted) == limit
    # another person still has their own
    assert user_b.client.post(f"/api/v1/ads/{_ad(user_b)}/ai-background", json=MOOD).status_code == 200


@pytest.mark.tc("SEC-RATE-001")
def test_a_blocked_address_is_refused_without_asking_the_ai(api_app, new_client, no_ai, painted, clock):
    sellers = [make_seller(new_client(), name) for name in ("asha", "bilal", "chitra", "dina")]
    ad_id = _ad(sellers[3])
    del api_app.dependency_overrides[get_rate_limiter]  # limits as in production from here on
    for seller in sellers[:3]:  # 20 each is all that one person may ask, 60 all that one address may
        answers = [seller.client.post("/api/v1/ads/999999/ai-background", json=MOOD) for _ in range(20)]
        assert {answer.status_code for answer in answers} == {404}

    refused = sellers[3].client.post(f"/api/v1/ads/{ad_id}/ai-background", json=MOOD)

    assert refused.status_code == 429
    assert "Retry-After" in refused.headers
    assert painted == []
