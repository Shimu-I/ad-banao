"""The ad check: the UT-VER cases from docs/testing/unit.md."""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.verification.ads import CANNOT, ISSUE, VERIFIED, Outcome, overall, verify_ad

BRAND = SimpleNamespace(name="Shonar Gram", tone_notes="")


def product(**changes: object) -> SimpleNamespace:
    base = {
        "name": "Mustard Oil",
        "price": Decimal("285"),
        "original_price": None,
        "currency": "BDT",
        "unit": "500 g",
        "key_features": [],
        "allowed_claims": [],
        "specs": {},
        "image_path": "products/abc.png",
    }
    return SimpleNamespace(**{**base, **changes})


SCENE = {
    "headline": "Mustard Oil",
    "tagline": "",
    "cta": "Order now",
    "description": "",
    "price": "৳285",
    "original_price": "",
    "unit": "500 g",
    "brand_name": "Shonar Gram",
    "photo_key": "products/abc.png",
}


def module(outcomes: list[Outcome], name: str) -> Outcome:
    return next(outcome for outcome in outcomes if outcome.module == name)


@pytest.mark.tc("UT-VER-001")
def test_a_price_mismatch_is_a_critical_issue_with_evidence():
    price = module(verify_ad(SCENE, product(price=Decimal("300")), BRAND, photo_is_stored=True), "price")

    assert (price.result, price.severity) == (ISSUE, "critical")
    assert price.evidence["price"] == {"on_ad": "৳285", "product": "৳300"}


@pytest.mark.tc("UT-VER-002")
def test_no_product_price_cannot_be_verified():
    price = module(verify_ad(SCENE, product(price=None), BRAND, photo_is_stored=True), "price")

    assert price.result == CANNOT


@pytest.mark.tc("UT-VER-003")
def test_a_changed_photo_warns_and_a_missing_photo_is_critical():
    changed = module(verify_ad(SCENE, product(image_path="products/new.png"), BRAND, photo_is_stored=True), "integrity")
    missing = module(verify_ad(SCENE, product(), BRAND, photo_is_stored=False), "integrity")

    assert (changed.result, changed.severity) == (ISSUE, "warning")
    assert (missing.result, missing.severity) == (ISSUE, "critical")


def outcome(result: str) -> Outcome:
    return Outcome(module="price", result=result, severity=None, message="")


@pytest.mark.tc("UT-VER-004")
@pytest.mark.parametrize(
    ("results", "expected"),
    [([VERIFIED, CANNOT], CANNOT), ([], CANNOT), ([ISSUE, VERIFIED], ISSUE)],
    ids=["cannot-beats-verified", "empty-is-never-verified", "issue-wins"],
)
def test_the_overall_result(results, expected):
    assert overall([outcome(result) for result in results]) == expected


@pytest.mark.tc("REG-025", "SEC-AUTHZ-005")
def test_extra_text_on_the_picture_is_checked_too():
    scene = {**SCENE, "layout": {"extras": [{"text": "Now only ৳1", "x": 10, "y": 10, "w": 40, "fs": 3}]}}

    claims = [
        outcome for outcome in verify_ad(scene, product(), BRAND, photo_is_stored=True) if outcome.module == "claims"
    ]

    assert claims[0].result == ISSUE
    assert any(outcome.evidence.get("found") == "1" for outcome in claims)


@pytest.mark.tc("REG-045")
def test_a_hidden_added_text_is_checked_as_soon_as_it_is_shown():
    def claims(**hidden):
        extras = [{"text": "Fresh"}, {"text": "Now only ৳1", **hidden}]
        return module(
            verify_ad({**SCENE, "layout": {"extras": extras}}, product(), BRAND, photo_is_stored=True), "claims"
        )

    assert claims(hidden=True).result == VERIFIED
    assert (claims().result, claims().evidence["field"]) == (ISSUE, "extra text 2")


@pytest.mark.tc("UT-VER-003")
def test_a_photo_that_cannot_be_read_is_critical():
    outcomes = verify_ad(SCENE, product(), BRAND, photo_is_stored=True, photo_is_readable=False)
    photo = module(outcomes, "integrity")

    assert (photo.result, photo.severity) == (ISSUE, "critical")
    assert photo.message == "The product photo could not be read."
    assert overall(outcomes) == ISSUE
