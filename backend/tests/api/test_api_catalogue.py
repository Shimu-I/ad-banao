"""Catalogue cases: brands, products, photos, readiness and copy (docs/testing/api.md, API-BRAND-*, API-PROD-*)."""

import hashlib

import pytest
from sqlalchemy import func, select

from app.db.models import Ad, Product
from app.providers.llm import FakeProvider
from tests.api.conftest import photo_bytes
from tests.support.plugin import use_ai_providers

BRANDS = "/api/v1/brands"
PRODUCTS = "/api/v1/products"
RUDE = "f" + "uck"  # a word on the moderation list, split so this file does not spell it


@pytest.mark.tc("API-BRAND-001")
def test_a_new_brand_is_listed(user_a):
    created = user_a.client.post(BRANDS, json={"name": "Rongdhonu"})
    listed = user_a.client.get(BRANDS)

    assert created.status_code == 201
    assert created.json()["name"] == "Rongdhonu"
    assert created.json()["id"] in [brand["id"] for brand in listed.json()["items"]]


@pytest.mark.tc("API-BRAND-002")
def test_brand_names_are_unique_among_active_brands_whatever_the_case(user_a):
    first = user_a.client.post(BRANDS, json={"name": "Rongdhonu"})
    again = user_a.client.post(BRANDS, json={"name": "rongdhonu"})
    archived = user_a.client.post(f"{BRANDS}/{first.json()['id']}/archive")
    after_archive = user_a.client.post(BRANDS, json={"name": "Rongdhonu"})

    assert first.status_code == 201
    assert again.status_code == 409
    assert archived.status_code == 200
    assert after_archive.status_code == 201


@pytest.mark.tc("API-BRAND-003")
def test_an_archived_brand_cannot_be_edited_until_restored(user_a):
    brand_id = user_a.brand["id"]

    archived = user_a.client.post(f"{BRANDS}/{brand_id}/archive")
    edit = user_a.client.patch(f"{BRANDS}/{brand_id}", json={"tone_notes": "friendly"})
    restored = user_a.client.post(f"{BRANDS}/{brand_id}/restore")
    edit_after = user_a.client.patch(f"{BRANDS}/{brand_id}", json={"tone_notes": "friendly"})

    assert archived.status_code == 200
    assert archived.json()["is_archived"] is True
    assert edit.status_code == 409
    assert restored.status_code == 200
    assert restored.json()["is_archived"] is False
    assert edit_after.status_code == 200


@pytest.mark.tc("API-BRAND-004")
@pytest.mark.tc("REG-013")
def test_logo_must_be_big_enough(user_a):
    url = f"{BRANDS}/{user_a.brand['id']}/logo"

    small = user_a.client.post(url, files={"file": ("s.png", photo_bytes((63, 63), "PNG"), "image/png")})
    fine = user_a.client.post(url, files={"file": ("l.png", photo_bytes((200, 200), "PNG"), "image/png")})

    assert small.status_code == 422
    assert "small" in str(small.json()["error"]).lower()
    assert fine.status_code == 200


@pytest.mark.tc("API-PROD-001")
def test_a_product_echoes_its_values_with_the_price_as_a_string(user_a):
    response = user_a.client.post(
        PRODUCTS,
        json={"brand_id": user_a.brand["id"], "name": "Sorisha Tel", "price": 285, "original_price": 320,
              "currency": "BDT", "unit": "500ml"},
    )  # fmt: skip

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Sorisha Tel"
    assert body["price"] == "285.00"
    assert body["original_price"] == "320.00"
    assert body["currency"] == "BDT"
    assert body["unit"].replace(" ", "") == "500ml"  # echoed in the canonical form "500 ml"


@pytest.mark.tc("API-PROD-002")
@pytest.mark.tc("REG-012")
@pytest.mark.parametrize(
    "change",
    [{"price": -1}, {"price": 320, "original_price": 285}, {"currency": "XYZ"}, {"name": ""}],
    ids=["negative-price", "original-below-price", "unknown-currency", "empty-name"],
)
def test_invalid_product_values_are_refused(user_a, change):
    product = {"brand_id": user_a.brand["id"], "name": "Sorisha Tel", "price": 285, "currency": "BDT", **change}

    assert user_a.client.post(PRODUCTS, json=product).status_code == 422


@pytest.mark.tc("API-PROD-003")
def test_rude_words_in_a_product_name_are_refused(user_a):
    response = user_a.client.post(PRODUCTS, json={"brand_id": user_a.brand["id"], "name": f"{RUDE} oil", "price": 100})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "inappropriate_text"


@pytest.mark.tc("API-PROD-004")
def test_the_photo_is_kept_byte_for_byte(user_a):
    photo = photo_bytes((800, 800), "JPEG", (200, 40, 40))

    upload = user_a.client.post(
        f"{PRODUCTS}/{user_a.product['id']}/image", files={"file": ("p.jpg", photo, "image/jpeg")}
    )
    served = user_a.client.get(f"{PRODUCTS}/{user_a.product['id']}/photo")

    assert upload.status_code == 200
    assert upload.json()["warnings"] == []
    assert hashlib.sha256(served.content).hexdigest() == hashlib.sha256(photo).hexdigest()


@pytest.mark.tc("UT-IMG-006", "REG-047")
def test_a_photo_too_small_for_an_ad_is_refused_and_the_old_one_stays(user_a):
    url = f"{PRODUCTS}/{user_a.product['id']}"
    before = user_a.client.get(f"{url}/photo").content

    tiny = user_a.client.post(f"{url}/image", files={"file": ("p.jpg", photo_bytes((319, 800)), "image/jpeg")})
    kept = user_a.client.get(f"{url}/photo").content
    small = user_a.client.post(f"{url}/image", files={"file": ("p.jpg", photo_bytes((320, 800)), "image/jpeg")})

    assert (tiny.status_code, tiny.json()["error"]["code"]) == (422, "too_small")
    assert kept == before
    assert small.status_code == 200
    assert [warning["code"] for warning in small.json()["warnings"]] == ["low_resolution"]


@pytest.mark.tc("API-PROD-005")
def test_the_same_photo_on_another_product_is_flagged(user_a):
    other = user_a.client.post(PRODUCTS, json={"brand_id": user_a.brand["id"], "name": "Ghee", "price": 900}).json()

    response = user_a.client.post(
        f"{PRODUCTS}/{other['id']}/image", files={"file": ("p.jpg", photo_bytes(), "image/jpeg")}
    )

    assert response.status_code == 200
    assert "duplicate_image" in [warning["code"] for warning in response.json()["warnings"]]


@pytest.mark.tc("API-PROD-006")
def test_a_product_without_a_photo_cannot_be_drawn(user_a):
    bare = user_a.client.post(PRODUCTS, json={"brand_id": user_a.brand["id"], "name": "Ghee", "price": 900}).json()

    response = user_a.client.get(f"{PRODUCTS}/{bare['id']}/readiness")

    assert response.status_code == 200
    assert response.json()["can_render"] is False
    assert "missing_image" in [issue["code"] for issue in response.json()["issues"]]


@pytest.mark.tc("API-PROD-007")
def test_generated_copy_with_fake_ai_is_grounded_and_not_saved(user_a, monkeypatch, db_session, api_app):
    use_ai_providers(api_app, monkeypatch, [FakeProvider()])
    product_id = user_a.product["id"]
    before = db_session.get(Product, product_id).description

    response = user_a.client.post(f"{PRODUCTS}/{product_id}/generate-copy", json={})

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "fake"
    assert body["issues"] == []
    assert body["headline"] == "Mustard Oil"
    db_session.expire_all()
    assert db_session.get(Product, product_id).description == before
    assert db_session.scalar(select(func.count()).select_from(Ad).where(Ad.product_id == product_id)) == 0


@pytest.mark.tc("API-PROD-008")
def test_generated_copy_without_ai_is_basic_with_a_warning(user_a, monkeypatch, api_app):
    use_ai_providers(api_app, monkeypatch, [])

    response = user_a.client.post(f"{PRODUCTS}/{user_a.product['id']}/generate-copy", json={})

    assert response.status_code == 200
    assert response.json()["source"] == "basic"
    assert response.json()["warnings"]
