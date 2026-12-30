from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.verification.ads import CANNOT, ISSUE, VERIFIED, overall, verify_ad

BRAND = SimpleNamespace(name="Shonar Gram", tone_notes="")


def _product(**over):
    base = dict(
        name="Mustard Oil",
        price=Decimal("285"),
        original_price=None,
        currency="BDT",
        unit="500 g",
        key_features=["Cold pressed"],
        allowed_claims=[],
        specs={},
        image_path="products/abc.png",
    )
    return SimpleNamespace(**{**base, **over})


def _scene(**over):
    base = dict(
        headline="Fresh Mustard Oil",
        tagline="Cold pressed",
        cta="Order now",
        description="Mustard oil from Shonar Gram, 500 g.",
        price="৳285",
        original_price="",
        unit="500 g",
        brand_name="Shonar Gram",
        photo_key="products/abc.png",
    )
    return {**base, **over}


def _by(outcomes, module):
    return [o for o in outcomes if o.module == module]


@pytest.mark.tc("UT-VER-004")
def test_a_matching_ad_is_verified_on_every_check():
    out = verify_ad(_scene(), _product(), BRAND, photo_is_stored=True)
    assert {o.module for o in out} == {"price", "claims", "brand", "integrity"}
    assert overall(out) == VERIFIED


@pytest.mark.tc("UT-VER-001")
def test_a_changed_price_is_an_issue():
    out = verify_ad(_scene(price="৳250"), _product(), BRAND, photo_is_stored=True)
    assert _by(out, "price")[0].result == ISSUE
    assert overall(out) == ISSUE
    assert _by(out, "price")[0].evidence["price"] == {"on_ad": "৳250", "product": "৳285"}


@pytest.mark.tc("UT-VER-005")
def test_an_invented_number_or_claim_in_the_words_is_an_issue():
    out = verify_ad(_scene(headline="Best oil, 50% off"), _product(), BRAND, photo_is_stored=True)
    found = {o.evidence.get("found") for o in _by(out, "claims")}
    assert "Best" in found
    assert "50" in found
    assert overall(out) == ISSUE


@pytest.mark.tc("UT-VER-005")
def test_a_claim_the_user_allowed_is_fine():
    out = verify_ad(
        _scene(tagline="Certified organic"), _product(allowed_claims=["Certified organic"]), BRAND, photo_is_stored=True
    )
    assert overall(out) == VERIFIED


@pytest.mark.tc("UT-VER-003")
def test_a_renamed_brand_a_new_photo_and_a_missing_photo_are_caught():
    assert _by(verify_ad(_scene(brand_name="Old"), _product(), BRAND, photo_is_stored=True), "brand")[0].result == ISSUE
    assert (
        _by(verify_ad(_scene(), _product(image_path="products/new.png"), BRAND, photo_is_stored=True), "integrity")[
            0
        ].result
        == ISSUE
    )
    assert _by(verify_ad(_scene(), _product(), BRAND, photo_is_stored=False), "integrity")[0].severity == "critical"


@pytest.mark.tc("UT-VER-002", "UT-VER-004")
def test_no_price_or_no_photo_means_cannot_verify_not_verified():
    out = verify_ad(_scene(photo_key=None), _product(price=None), BRAND, photo_is_stored=False)
    assert _by(out, "price")[0].result == CANNOT
    assert _by(out, "integrity")[0].result == CANNOT
    assert overall(out) == CANNOT
