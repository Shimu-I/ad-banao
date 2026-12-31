"""One way to write a price, on the ad and in the post text (P5-12).

The web app writes the post text with web/src/shared/lib/money.ts; money.test.ts there has the same table of prices.
"""

from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.domain.ads import build_scene, post_texts
from app.domain.catalog import PostPlatform
from app.domain.money import format_price
from app.verification.ads import verify_ad

BRAND = SimpleNamespace(name="Shonar Gram", logo_path=None, tone_notes="")


def _product(price="1000", original_price=None):
    return SimpleNamespace(
        id=1,
        name="Mustard Oil",
        price=Decimal(price),
        original_price=original_price and Decimal(original_price),
        currency="BDT",
        unit="1 L",
        key_features=[],
        allowed_claims=[],
        specs={},
        image_path="products/1.png",
    )


def _scene(product, language):
    texts = {"headline": "Mustard Oil", "tagline": "", "cta": "Buy", "description": ""}
    look = {"size": "fb", "template": "forest", "background": None, "copy_source": "basic"}
    return build_scene(product, BRAND, language=language, texts=texts, **look)


def _price_check(scene, product):
    outcomes = verify_ad(scene, product, BRAND, photo_is_stored=True)
    return next(outcome for outcome in outcomes if outcome.module == "price")


@pytest.mark.tc("UT-FMT-004")
@pytest.mark.parametrize(
    ("amount", "currency", "locale", "text"),
    [
        ("1000", "BDT", "en", "৳1,000"),
        ("1000.00", "BDT", "en", "৳1,000"),
        ("1000.5", "BDT", "en", "৳1,000.50"),
        ("1234567", "BDT", "en", "৳1,234,567"),
        ("5", "USD", "en", "$5"),
        ("5", "JPY", "en", "JPY 5"),
        ("1000", "BDT", "bn", "৳১,০০০"),
        ("1000.5", "BDT", "bn", "৳১,০০০.৫০"),
        ("1234567", "BDT", "bn", "৳১,২৩৪,৫৬৭"),
        ("5", "JPY", "bn", "JPY ৫"),
    ],
)
def test_a_price_is_written_in_one_way(amount, currency, locale, text):
    assert format_price(Decimal(amount), currency, locale) == text


@pytest.mark.tc("UT-FMT-004")
@pytest.mark.parametrize(("language", "price", "before"), [("en", "৳1,000", "৳1,200"), ("bn", "৳১,০০০", "৳১,২০০")])
def test_the_ad_shows_the_price_in_the_digits_of_its_language(language, price, before):
    scene = _scene(_product("1000", "1200"), language)

    assert (scene["price"], scene["original_price"]) == (price, before)


@pytest.mark.tc("UT-FMT-004")
@pytest.mark.parametrize("shown", ["৳১,০০০", "৳1,000"])  # Bangla ads made before P5-12 have the second
def test_the_price_check_reads_both_kinds_of_digits_on_a_bangla_ad(shown):
    product = _product()

    assert _price_check({**_scene(product, "bn"), "price": shown}, product).result == "verified"


@pytest.mark.tc("UT-FMT-004")
@pytest.mark.parametrize(
    ("language", "shown"),
    [("bn", "৳১,০০১"), ("bn", "৳1,001"), ("bn", ""), ("en", "৳১,০০০"), ("en", "৳1000")],
)
def test_the_price_check_still_finds_another_price(language, shown):
    product = _product()
    outcome = _price_check({**_scene(product, language), "price": shown}, product)

    assert (outcome.result, outcome.severity) == ("issue_found", "critical")
    assert outcome.evidence["price"] == {"on_ad": shown, "product": format_price(product.price, "BDT", language)}


@pytest.mark.tc("UT-FMT-004")
def test_the_post_for_instagram_is_kept_with_the_others():
    scene = {"post": {"texts": {"instagram": "৳1,000", "tiktok": "no"}, "info": {}}}

    assert post_texts(scene) == {PostPlatform.INSTAGRAM: "৳1,000"}
