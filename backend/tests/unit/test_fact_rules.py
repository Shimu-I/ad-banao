"""The rules about facts: the maths of an offer, its last day, the logo, and claims in Bangla (P6-03)."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.ai.playbook.loader import load_playbook
from app.domain.check_rules import RULES
from app.domain.grounding import BANGLA_CLAIMS, check_generated_text, facts_from_product
from app.verification.ads import overall
from app.verification.rules import RuleContext, run_rules

TODAY = date(2027, 1, 10)
LOGO = "brands/new.png"
BRAND = SimpleNamespace(name="Shonar Gram", tone_notes="", logo_path=LOGO)
PRODUCT = SimpleNamespace(
    name="Mustard Oil",
    price=Decimal("1000"),
    original_price=Decimal("1500"),  # 33.33% off
    currency="BDT",
    unit="500 g",
    key_features=["Cold pressed"],
    allowed_claims=[],
    specs={},
    image_path="products/abc.png",
)
SCENE = {
    "headline": "Mustard Oil",
    "tagline": "Cold pressed",
    "cta": "Order now",
    "description": "",
    "price": "৳1,000",
    "original_price": "৳1,500",
    "unit": "500 g",
    "brand_name": "Shonar Gram",
    "photo_key": "products/abc.png",
    "logo_key": LOGO,
}
AD = RuleContext(SCENE, PRODUCT, BRAND, photo_is_stored=True, today=TODAY)


def _with(**scene):
    return replace(AD, scene={**SCENE, **scene})


def _run(ctx):
    found = run_rules(ctx, RULES)
    return {one.rule: one for one in found}, overall(found)


# --- the maths of an offer ---


@pytest.mark.parametrize(
    ("words", "result"),
    [
        ("33% off", "verified"),
        ("34% off", "verified"),  # within one point, as people round
        ("35% off", "issue_found"),
        ("32.3% discount", "issue_found"),
        ("Save 50% today", "issue_found"),
        ("৩৩% ছাড়", "verified"),
        ("৫০% ছাড়", "issue_found"),
        ("৫০% পর্যন্ত ছাড়", "issue_found"),
        ("ছাড় ৫০%", "issue_found"),
        ("৫০ শতাংশ ডিসকাউন্ট", "issue_found"),
        ("70% cotton", "verified"),  # no discount
    ],
)
@pytest.mark.parametrize("place", ["headline", "badge"])
def test_a_discount_must_be_the_one_of_the_prices(words, result, place):
    found, _ = _run(_with(**{place: words}))

    assert found["offer_maths"].result == result


def test_a_wrong_discount_blocks_and_says_what_is_right():
    found, outcome = _run(_with(badge="50% off"))
    issue = found["offer_maths"]

    assert outcome == "issue_found"
    assert (issue.module, issue.severity, issue.blocking, issue.code) == ("price", "critical", True, "discount_wrong")
    assert issue.values == {"field": "badge", "said": "50", "real": "33.33"}


def test_added_words_count_unless_they_are_hidden():
    extra = {"text": "50% off"}

    assert _run(_with(layout={"extras": [extra]}))[0]["offer_maths"].result == "issue_found"
    assert _run(_with(layout={"extras": [{**extra, "hidden": True}]}))[0]["offer_maths"].result == "verified"


def test_a_discount_of_the_sellers_own_offer_may_be_about_something_else():
    assert _run(_with(badge="50% off", offer="50% off the second bottle"))[0]["offer_maths"].result == "verified"


@pytest.mark.parametrize("before", ["900", "1000"])
def test_the_price_before_must_be_higher(before):
    product = SimpleNamespace(**{**vars(PRODUCT), "original_price": Decimal(before)})

    found, outcome = _run(replace(AD, product=product))

    assert (found["offer_maths"].code, outcome) == ("no_saving", "issue_found")


def test_without_a_price_before_there_is_no_maths():
    product = SimpleNamespace(**{**vars(PRODUCT), "original_price": None})

    assert "offer_maths" not in _run(replace(_with(original_price=""), product=product))[0]


# --- the last day ---


@pytest.mark.parametrize(
    ("last_day", "result"), [(date(2027, 1, 9), "issue_found"), (TODAY, "verified"), (date(2027, 2, 1), "verified")]
)
def test_an_offer_that_is_over_blocks(last_day, result):
    found, outcome = _run(replace(AD, offer_ends_on=last_day))
    one = found["offer_running"]

    assert (one.result, outcome) == (result, result)
    assert one.values == {"last_day": last_day.isoformat()}


def test_an_offer_without_a_last_day_is_not_checked():
    assert "offer_running" not in _run(AD)[0]


# --- the logo ---


@pytest.mark.parametrize(
    ("ctx", "code"),
    [
        (AD, "logo_ok"),
        (_with(logo_key=None), "logo_missing"),
        (_with(logo_key="brands/old.png"), "logo_replaced"),
        (replace(AD, brand=SimpleNamespace(**{**vars(BRAND), "logo_path": None})), "logo_replaced"),
        (replace(AD, logo_is_stored=False), "logo_lost"),
        (replace(AD, logo_is_intact=False), "logo_damaged"),
    ],
)
def test_the_logo_is_the_brands_and_whole_but_only_advises(ctx, code):
    found, outcome = _run(ctx)

    assert found["logo_matches"].code == code
    assert found["logo_matches"].result == ("verified" if code == "logo_ok" else "issue_found")
    assert outcome == "verified"


def test_no_logo_and_a_hidden_logo_are_not_checked():
    bare = replace(_with(logo_key=None), brand=SimpleNamespace(name="Shonar Gram", tone_notes=""))

    assert "logo_matches" not in _run(bare)[0]
    assert "logo_matches" not in _run(_with(logo_key="x.png", layout={"logo": {"hidden": True}}))[0]


# --- claims ---


def _claims(text, **product):
    facts = facts_from_product(SimpleNamespace(**{**vars(PRODUCT), **product}), BRAND)
    return [one.found for one in check_generated_text({"headline": text}, facts) if one.code == "risky_claim"]


def test_bangla_claims_need_support_like_english_ones():
    assert _claims("বাংলাদেশের সেরা তেল") == ["সেরা"]
    assert _claims("শতভাগ খাঁটি, গ্যারান্টিসহ") == ["গ্যারান্টি", "শতভাগ"]
    assert _claims("বাংলাদেশের সেরা তেল", allowed_claims=["সেরা তেল"]) == []
    assert _claims("ঘরের স্বাদ") == []


def test_the_playbook_bans_the_claims_the_check_finds():
    assert tuple(load_playbook().copy_rules.banned_claims.bn) == BANGLA_CLAIMS


@pytest.mark.parametrize("text", ["A sweet treat", "Festive treats for Eid", "Treat yourself", "Treat your family"])
def test_a_treat_to_eat_is_no_health_claim(text):
    assert _claims(text) == []


@pytest.mark.parametrize(
    "text", ["Treats acne", "This oil treats your skin", "Treat your hair loss", "It can treat diabetes"]
)
def test_treating_an_illness_is_one(text):
    assert len(_claims(text)) == 1
