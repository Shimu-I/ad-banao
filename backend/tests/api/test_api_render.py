"""The render spec and the preview of an ad that is not saved yet (P4-06)."""

import io

import pytest
from PIL import Image
from sqlalchemy import func, select

from app.api.v1.limits import get_rate_limiter
from app.db.models import AdVersion, File
from app.domain.rate_limits import PREVIEW

SPEC = "/api/v1/render/spec"
PREVIEWS = "/api/v1/render/preview"
ADS = "/api/v1/ads"


def _ad(seller, **choices):
    response = seller.client.post(f"/api/v1/products/{seller.product['id']}/ads", json=choices)
    assert response.status_code == 201, response.text
    return response.json()


def _preview(seller, ad, **changes):
    return seller.client.post(PREVIEWS, json={"ad_id": ad["id"], **changes})


def _picture(response):
    assert response.status_code == 200, response.text
    return Image.open(io.BytesIO(response.content)).convert("RGB")


@pytest.mark.tc("API-RND-001")
@pytest.mark.readonly
def test_the_spec_is_kept_by_the_browser_and_asked_for_again_by_its_version(anonymous):
    first = anonymous.get(SPEC)
    etag = first.headers["etag"]

    assert first.status_code == 200
    assert etag == f'"{first.json()["version"]}"'
    assert first.headers["cache-control"] == "private, max-age=300"
    for known in (etag, f"W/{etag}", f'"older", {etag}', "*"):  # a proxy that compresses the answer adds the W/
        again = anonymous.get(SPEC, headers={"If-None-Match": known})
        assert (again.status_code, again.content, again.headers["etag"]) == (304, b"", etag)
    assert anonymous.get(SPEC, headers={"If-None-Match": '"older"'}).status_code == 200


@pytest.mark.tc("API-RND-001")
@pytest.mark.readonly
def test_every_background_of_the_spec_has_its_picture(anonymous):
    listed = anonymous.get(SPEC).json()["backgrounds"]

    assert len(listed) == 4
    for one in listed:
        picture = anonymous.get(one["image_url"])
        assert picture.status_code == 200
        assert picture.headers["content-type"] == "image/jpeg"
        assert picture.headers["cache-control"] == "private, max-age=86400"
    assert anonymous.get("/api/v1/render/background?key=space").status_code == 404


@pytest.mark.tc("API-RND-002")
def test_a_preview_shows_the_change_and_saves_nothing(user_a, db_session):
    ad = _ad(user_a, size="fb", template="forest")
    rows = [select(func.count(model.id)) for model in (AdVersion, File)]
    before = [db_session.scalar(row) for row in rows]

    response = _preview(user_a, ad, template="cream", layout={"photo": {"hidden": True}})
    picture = _picture(response)

    assert response.headers["content-type"] == "image/png"
    assert response.headers["cache-control"] == "private, no-store"
    assert picture.size == (600, 315)
    assert picture.getpixel((2, 2)) == (0xF6, 0xF0, 0xE4)  # cream, where the hidden photo was
    assert [db_session.scalar(row) for row in rows] == before
    assert user_a.client.get(f"{ADS}/{ad['id']}").json() == ad


@pytest.mark.tc("API-RND-002")
def test_a_preview_is_what_saving_the_same_change_draws(user_a):
    ad = _ad(user_a)
    change = {"size": "ig", "headline": "Fresh today", "background": "teal-wash", "layout": {"price": {"x": 40}}}

    preview = _picture(_preview(user_a, ad, **change))
    saved = user_a.client.patch(f"{ADS}/{ad['id']}", json=change)
    final = _picture(user_a.client.get(saved.json()["image_url"])).resize(preview.size, Image.Resampling.LANCZOS)

    differences = [abs(one - other) for one, other in zip(preview.tobytes(), final.tobytes(), strict=True)]
    assert sum(differences) / len(differences) < 1.5


@pytest.mark.tc("API-RND-002")
def test_a_preview_without_changes_shows_the_saved_ad(user_a):
    assert _picture(_preview(user_a, _ad(user_a, size="story"))).size == (338, 600)


@pytest.mark.tc("API-RND-002")
def test_an_approval_survives_a_preview(user_a):
    ad = _ad(user_a)
    user_a.client.post(f"{ADS}/{ad['id']}/verify")
    assert user_a.client.post(f"{ADS}/{ad['id']}/approve").status_code == 200

    _picture(_preview(user_a, ad, headline="Something else"))

    assert user_a.client.get(f"{ADS}/{ad['id']}").json()["approved"] is True


@pytest.mark.tc("API-RND-002")
@pytest.mark.parametrize(
    "change",
    [
        {"size": "tiktok"},
        {"template": "neon"},
        {"background": "space"},
        {"headline": ""},
        {"layout": {"headline": {"x": 400}}},
        {"price": "৳1"},  # the price belongs to the product
        {"photo_key": "somebody-elses.jpg"},
    ],
)
def test_a_change_that_cannot_be_saved_has_no_preview(user_a, change):
    assert _preview(user_a, _ad(user_a), **change).status_code == 422


@pytest.mark.tc("API-RND-002")
def test_words_that_cannot_be_saved_have_no_preview(user_a):
    ad = _ad(user_a)
    saved = user_a.client.patch(f"{ADS}/{ad['id']}", json={"headline": "This is shit quality"})

    shown = _preview(user_a, ad, headline="This is shit quality")

    assert (saved.status_code, shown.status_code) == (422, 422)


@pytest.mark.tc("API-RND-002")
def test_a_preview_needs_the_ads_own_workspace(user_a, user_b, anonymous):
    ad = _ad(user_a)

    assert _preview(user_b, ad).status_code == 404
    assert anonymous.post(PREVIEWS, json={"ad_id": ad["id"]}).status_code == 401


@pytest.mark.tc("API-RND-002")
def test_previews_have_a_limit_of_their_own(user_a, api_app, clock, monkeypatch):
    ad = _ad(user_a)
    del api_app.dependency_overrides[get_rate_limiter]
    monkeypatch.setattr("app.services.drawings.render_scene", lambda *args, **kwargs: b"\x89PNG")

    answers = [_preview(user_a, ad).status_code for _ in range(PREVIEW.per_account.times)]
    refused = _preview(user_a, ad)

    assert set(answers) == {200}
    assert refused.status_code == 429
    assert int(refused.headers["Retry-After"]) > 0
    assert user_a.client.post(f"/api/v1/products/{user_a.product['id']}/generate-copy").status_code == 200
