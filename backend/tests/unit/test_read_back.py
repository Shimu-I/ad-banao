"""Reading the words back out of the picture: how the server compares them, and the rule (P6-05)."""

import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.domain.catalog import AdSize
from app.domain.check_rules import RULES
from app.domain.read_back import LIKENESS, languages_of, likeness, words_of
from app.domain.readability import Area, MeasuredAd, TextSpot
from app.rendering.compositor import measure_design
from app.verification.ads import overall
from app.verification.rules import RuleContext, run_rules
from tests.unit.test_designed_ads import ARCHETYPES, BANGLA, ENGLISH, _scene

READINGS = json.loads((Path(__file__).resolve().parents[1] / "goldens" / "read_back.json").read_text("utf-8"))["pairs"]
RULE = "words_read_back"
SCENE = {
    "headline": "Pure mustard oil",
    "tagline": "ঘানিতে ভাঙা",
    "cta": "Order now",
    "price": "৳1,299",
    "original_price": "৳1,499",
    "badge": "13% off",
    "contact": "WhatsApp +8801711223344",
    "layout": {"extras": [{"text": "gone", "hidden": True}, {"text": "New today"}]},
}


def _spot(piece):
    return TextSpot(piece, Area(10, 20, 60, 30), pixels=60, bold=True, contrast=9, unevenness=0, on_shape=False)


PICTURE = MeasuredAd(AdSize.IG, (_spot("headline"), _spot("price")), product=None, safe=Area(0, 0, 100, 100))
AD = RuleContext(
    SCENE,
    SimpleNamespace(
        name="Oil", price=None, original_price=None, currency="BDT", unit="", key_features=[], allowed_claims=[],
        specs={}, image_path="a.png",
    ),
    SimpleNamespace(name="B", tone_notes=""),
    photo_is_stored=True,
    picture=PICTURE,
)  # fmt: skip


def _found(read, **more):
    """What the rule says about this reading."""
    return [one for one in run_rules(replace(AD, read=read, **more), RULES) if one.rule == RULE]


# --- how alike two texts are ---


@pytest.mark.parametrize("pair", READINGS, ids=lambda pair: pair["read"][:20])
def test_what_tesseract_reads_in_a_clear_ad_is_close_enough(pair):
    assert likeness(pair["read"], pair["words"]) >= LIKENESS


@pytest.mark.parametrize(
    ("read", "words"),
    [
        ("pure  MUSTARD\noil.", "Pure mustard oil"),  # case, spaces, lines and stops say nothing
        ("৳1,299", "৳১,২৯৯"),  # the same number in the other digits
        ("ছা\u09a1\u09bc", "ছা\u09dc"),  # two ways to write one letter
        ("%1299", "৳1,299"),  # no language file knows the taka sign
    ],
)
def test_what_a_person_reads_the_same_is_the_same(read, words):
    assert likeness(read, words) == 1


@pytest.mark.parametrize(
    ("read", "words"),
    [
        ("৳1,599", "৳1,299"),
        ("", "Order now"),
        ("Order", "Order now today"),
        ("BY, DY", "৳১,২৯৯"),
        ("Pure mustard oil and much more that is not in the ad", "Pure mustard oil"),
    ],
)
def test_other_words_are_not_close_enough(read, words):
    assert likeness(read, words) < LIKENESS


def test_words_without_any_letter_have_nothing_to_compare():
    assert likeness("", "***") == 1


# --- which words, in which language ---


def test_the_words_of_a_piece_come_from_the_ad():
    pieces = ["headline", "tagline", "button", "price", "badge", "contact", "extra text 1", "extra text 2"]

    assert [words_of(SCENE, piece) for piece in pieces] == [
        "Pure mustard oil", "ঘানিতে ভাঙা", "Order now", "৳1,299", "13% off", "WhatsApp +8801711223344", "New today", "",
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("text", "languages"),
    [
        ("Order now", ["en"]),
        ("৳1,299", ["en"]),
        ("এখনই অর্ডার করুন", ["bn"]),
        ("৳১,২৯৯", ["bn"]),
        ("১৩% ছাড়", ["bn"]),
        ("ফোন WhatsApp", ["bn", "en"]),
        ("500 গ্রাম", ["bn"]),
        ("***", ["en"]),
    ],
)
def test_each_text_is_read_with_the_languages_of_its_letters(text, languages):
    assert languages_of(text) == languages


# --- where to look ---


@pytest.mark.parametrize("words", [ENGLISH, BANGLA], ids=["en", "bn"])
@pytest.mark.parametrize("archetype", list(ARCHETYPES))
def test_only_the_price_itself_is_read_not_the_old_one_beside_it(archetype, words):
    spots = {one.piece: one for one in measure_design(_scene(archetype, AdSize.IG, **words)).texts}
    price, alone = (
        spots["price"],
        measure_design(_scene(archetype, AdSize.IG, **{**words, "original_price": "", "unit": ""})),
    )

    assert price.reading.share < 0.8 * price.box.share
    assert price.box.holds(price.reading, 0.01)
    (only,) = [one for one in alone.texts if one.piece == "price"]
    assert only.reading == only.box
    assert spots["headline"].reading == spots["headline"].box


def test_the_edge_of_a_shape_is_not_read():
    spot = replace(_spot("button"), on_shape=True)

    assert spot.reading == Area(10, 20.8, 60, 29.2)


# --- the rule ---


def test_nothing_is_said_when_nobody_read_the_picture():
    assert _found(None) == []


def test_words_that_were_read_back_pass():
    (found,) = _found({"headline": "Pure mustard oil", "price": "1,299"})

    assert (found.result, found.module, found.code, found.severity) == ("verified", "ocr", "read_ok", None)
    assert found.evidence == {"headline": 1.0, "price": 1.0}


def test_words_that_were_not_read_back_are_named():
    (found,) = _found({"headline": "Pure mustard oil", "price": "৳1,599"})

    assert (found.result, found.code, found.severity) == ("issue_found", "read_differs", "suggestion")
    assert found.values == {"pieces": ["price"]}
    assert "price" in found.message
    assert "headline" not in found.message


def test_a_piece_the_browser_left_out_was_not_read():
    (found,) = _found({"headline": "Pure mustard oil"})

    assert found.values == {"pieces": ["price"]}


@pytest.mark.parametrize("read", [{}, {"headline": " ", "price": ""}])
def test_an_empty_reading_proves_nothing(read):
    (found,) = _found(read)

    assert (found.result, found.code) == ("cannot_verify", "read_nothing")


def test_an_ad_without_words_proves_nothing_either():
    (found,) = _found({}, picture=replace(PICTURE, texts=()))

    assert found.result == "cannot_verify"


def test_the_reading_is_advice_and_cannot_change_the_result_of_an_ad():
    wrong = run_rules(replace(AD, read={}), RULES)
    right = run_rules(replace(AD, read={"headline": "Pure mustard oil", "price": "1299"}), RULES)

    assert overall(wrong) == overall(right) == overall(run_rules(AD, RULES))
    assert [rule.tier for rule in RULES if rule.code == RULE] == [2]
