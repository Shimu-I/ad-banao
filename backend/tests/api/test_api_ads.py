"""Ads, verification, approval and download (docs/testing/api.md, API-AD-*, API-VER-*, API-APPR-001/002)."""

import io
import json
from datetime import timedelta

import pytest
from PIL import Image

from app.db.models import Ad, Product
from tests.support.plugin import use_ai_providers

PRODUCTS = "/api/v1/products"
ADS = "/api/v1/ads"


def _ad(seller, **choices):
    response = seller.client.post(f"{PRODUCTS}/{seller.product['id']}/ads", json=choices)
    assert response.status_code == 201, response.text
    return response.json()


def _verified(seller, ad):
    response = seller.client.post(f"{ADS}/{ad['id']}/verify")
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.tc("API-AD-001")
def test_a_draft_ad_comes_with_its_picture(user_a):
    ad = _ad(user_a, size="fb", template="forest")
    image = user_a.client.get(ad["image_url"])

    assert ad["status"] == "draft"
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(image.content)).size == (1200, 630)


@pytest.mark.tc("API-AD-002")
def test_a_product_without_a_photo_gets_no_ad(user_a):
    bare = user_a.client.post(PRODUCTS, json={"brand_id": user_a.brand["id"], "name": "Ghee", "price": 900}).json()

    response = user_a.client.post(f"{PRODUCTS}/{bare['id']}/ads", json={})

    assert response.status_code == 422
    assert "missing_image" in str(response.json()["error"]["details"])


@pytest.mark.tc("API-AD-003")
def test_an_unknown_size_is_refused_naming_the_valid_ones(user_a):
    response = user_a.client.post(f"{PRODUCTS}/{user_a.product['id']}/ads", json={"size": "tiktok"})

    assert response.status_code == 422
    assert "fb" in str(response.json()["error"]["message"])


@pytest.mark.tc("API-AD-004")
def test_an_edit_cancels_the_approval(user_a):
    ad = _ad(user_a)
    _verified(user_a, ad)
    assert user_a.client.post(f"{ADS}/{ad['id']}/approve").status_code == 200

    edited = user_a.client.patch(f"{ADS}/{ad['id']}", json={"headline": "Fresh and pure"})

    assert edited.status_code == 200
    assert edited.json()["approved"] is False
    assert edited.json()["status"] == "draft"


@pytest.mark.tc("API-AD-005")
def test_empty_text_is_refused(user_a):
    ad = _ad(user_a)

    assert user_a.client.patch(f"{ADS}/{ad['id']}", json={"headline": None}).status_code == 422


@pytest.mark.tc("API-AD-006")
def test_a_layout_edit_is_kept_and_changes_the_picture(user_a):
    ad = _ad(user_a)
    before = user_a.client.get(ad["image_url"]).headers["etag"]
    layout = {"photo": {"x": 10.0, "y": 20.0, "zoom": 1.5}}

    edited = user_a.client.patch(f"{ADS}/{ad['id']}", json={"layout": layout})
    shown = user_a.client.get(f"{ADS}/{ad['id']}")
    after = user_a.client.get(ad["image_url"]).headers["etag"]

    assert edited.status_code == 200
    assert shown.json()["layout"]["photo"] == {**shown.json()["layout"]["photo"], **layout["photo"]}
    assert after != before


@pytest.mark.tc("API-AD-007")
def test_rewrite_with_ai_replaces_the_field(user_a, monkeypatch, scripted_ai, api_app):
    ad = _ad(user_a)
    reply = {
        "headline": "Cook with Mustard Oil",
        "tagline": "Mustard Oil",
        "description": "Mustard Oil.",
        "cta": "Shop now",
    }
    ai = scripted_ai(json.dumps(reply))
    use_ai_providers(api_app, monkeypatch, [ai])

    response = user_a.client.post(f"{ADS}/{ad['id']}/rewrite", json={"field": "headline"})

    assert response.status_code == 200, response.text
    assert response.json()["headline"] == "Cook with Mustard Oil"
    assert response.json()["tagline"] == ad["tagline"]  # only the asked field changes
    assert ad["copy_source"] == "basic"
    assert response.json()["copy_source"] == "mixed"  # one field from the AI, the rest still basic


@pytest.mark.tc("API-AD-008")
def test_rewrite_without_ai_is_refused_and_changes_nothing(user_a):
    ad = _ad(user_a)

    response = user_a.client.post(f"{ADS}/{ad['id']}/rewrite", json={"field": "headline"})

    assert response.status_code == 409
    assert user_a.client.get(f"{ADS}/{ad['id']}").json()["headline"] == ad["headline"]


@pytest.mark.tc("API-AD-009")
def test_the_ad_list_pages_newest_first(user_a, db_session, model_factories):
    first = db_session.get(Ad, _ad(user_a)["id"])
    product = db_session.get(Product, user_a.product["id"])
    for n in range(1, 60):
        model_factories.AdFactory.create_sync(
            product=product, scene=first.scene, created_at=first.created_at + timedelta(minutes=n)
        )

    page_one = user_a.client.get(ADS, params={"limit": 50})
    page_two = user_a.client.get(ADS, params={"limit": 50, "cursor": page_one.json()["next_cursor"]})

    assert len(page_one.json()["items"]) == 50
    assert len(page_two.json()["items"]) == 10
    stamps = [ad["created_at"] for ad in page_one.json()["items"] + page_two.json()["items"]]
    assert stamps == sorted(stamps, reverse=True)
    assert page_two.json()["items"][-1]["id"] == first.id


@pytest.mark.tc("API-VER-001")
def test_a_clean_ad_is_verified(user_a):
    ad = _ad(user_a)

    report = _verified(user_a, ad)

    assert report["result"] == "verified"
    assert user_a.client.get(f"{ADS}/{ad['id']}").json()["status"] == "verified"
    assert {"price", "claims", "brand", "integrity"} <= {check["module"] for check in report["checks"]}


@pytest.mark.tc("API-VER-002")
def test_a_price_change_after_the_ad_is_found(user_a):
    ad = _ad(user_a)
    changed = user_a.client.patch(f"{PRODUCTS}/{user_a.product['id']}", json={"price": "300"})
    assert changed.status_code == 200, changed.text

    report = _verified(user_a, ad)

    assert report["result"] == "issue_found"
    assert user_a.client.get(f"{ADS}/{ad['id']}").json()["status"] == "needs_fix"
    price = next(check for check in report["checks"] if check["module"] == "price")
    assert price["result"] == "issue_found"
    assert price["severity"] == "critical"


@pytest.mark.tc("API-VER-003")
def test_a_report_goes_stale_after_an_edit(user_a):
    ad = _ad(user_a)
    _verified(user_a, ad)
    user_a.client.patch(f"{ADS}/{ad['id']}", json={"headline": "New words"})

    response = user_a.client.get(f"{ADS}/{ad['id']}/verification")

    assert response.status_code == 200
    assert response.json()["current"] is False


@pytest.mark.tc("API-APPR-001")
def test_approval_needs_a_current_verified_report(user_a):
    ad = _ad(user_a)

    early = user_a.client.post(f"{ADS}/{ad['id']}/approve")
    _verified(user_a, ad)
    later = user_a.client.post(f"{ADS}/{ad['id']}/approve")

    assert early.status_code == 409
    assert early.json()["error"]["code"] == "not_verified"
    assert later.status_code == 200
    assert later.json()["approved"] is True


@pytest.mark.tc("API-APPR-002")
def test_download_waits_for_approval(user_a):
    ad = _ad(user_a)

    early = user_a.client.get(f"{ADS}/{ad['id']}/download")
    _verified(user_a, ad)
    user_a.client.post(f"{ADS}/{ad['id']}/approve")
    later = user_a.client.get(f"{ADS}/{ad['id']}/download")

    assert early.status_code == 409
    assert early.json()["error"]["code"] == "not_approved"
    assert later.status_code == 200
    assert "attachment" in later.headers["content-disposition"]
    assert later.headers["content-type"] == "image/png"


@pytest.mark.tc("UT-VER-003")
def test_an_ad_whose_photo_cannot_be_read_fails_the_check_and_cannot_be_approved(user_a, api_app, db_session):
    ad = _ad(user_a)
    assert _verified(user_a, ad)["result"] == "verified"
    assert user_a.client.post(f"{ADS}/{ad['id']}/approve").status_code == 200
    storage = api_app.state.resources.storage
    key = db_session.get(Product, user_a.product["id"]).image_path
    whole = storage.get(key)
    storage.put(key, whole[: len(whole) // 2])  # the stored file was damaged
    try:
        report = _verified(user_a, ad)
        approval = user_a.client.post(f"{ADS}/{ad['id']}/approve")
        download = user_a.client.get(f"{ADS}/{ad['id']}/download")
    finally:
        storage.put(key, whole)

    photo = next(check for check in report["checks"] if check["module"] == "integrity")
    assert report["result"] == "issue_found"
    assert (photo["severity"], photo["message"]) == ("critical", "The product photo could not be read.")
    assert user_a.client.get(f"{ADS}/{ad['id']}").json()["status"] == "needs_fix"
    assert approval.status_code == 409
    assert download.status_code == 409  # the earlier approval is taken back too
