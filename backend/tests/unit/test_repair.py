"""Repairing what the checks find: each fix, when it is kept, and when to stop (P6-04)."""

import io
import unicodedata
from dataclasses import replace
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from PIL import Image

from app.ai.planner.plan import make_plan
from app.ai.planner.scene import variant_scene
from app.ai.router import AiRouter
from app.domain.check_rules import RULES
from app.domain.grounding import facts_from_product
from app.domain.product_look import ProductLook
from app.rendering.drawing import measure_scene
from app.verification.ads import overall
from app.verification.repair import MAX_ROUNDS, Judge, repair
from app.verification.rules import REGISTRY, Finding, FixableRule, RuleContext, run_rules
from app.verification.rules.base import NewWords
from tests.unit.test_planner import BRIEF

BRAND = SimpleNamespace(name="Shonar Gram", tone_notes="", logo_path=None)
PRODUCT = SimpleNamespace(
    id=7,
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
    "size": "fb",
    "template": "forest",
    "background": None,
    "language": "en",
    "headline": "Mustard Oil",
    "tagline": "Cold pressed",
    "cta": "Order now",
    "description": "",
    "price": "৳1,000",
    "original_price": "৳1,500",
    "unit": "500 g",
    "brand_name": "Shonar Gram",
    "photo_key": "products/abc.png",
    "logo_key": None,
}
WORDS = NewWords(
    {"headline": "Cold pressed oil", "tagline": "For every day", "cta": "Shop now", "description": "Oil."}, "basic"
)


def _photo():
    out = io.BytesIO()
    Image.new("RGB", (600, 600), "#c8a46a").save(out, "PNG")
    return out.getvalue()


PHOTO = _photo()


class _Photos:
    def get(self, key):
        return PHOTO


def _context(scene, **changes):
    full = {**SCENE, **scene}
    ctx = RuleContext(full, PRODUCT, BRAND, photo_is_stored=True, picture=measure_scene(full, _Photos()), words=WORDS)
    return replace(ctx, **changes)


def _repair(scene, rules=None, **changes):
    """The repaired scene, what was fixed, and the outcome afterwards."""

    def look(one):
        return _context(one, **changes)

    done = repair({**SCENE, **scene}, Judge(look, RULES), only=rules)
    return done, {(one.rule, one.fixed_by) for one in done.fixed}, overall(done.findings)


def test_a_clean_ad_is_left_as_it_is():
    done, fixed, outcome = _repair({})

    assert (done.scene, fixed, outcome, done.changed) == (SCENE, set(), "verified", False)


@pytest.mark.parametrize("field", ["price", "original_price", "unit"])
def test_the_price_comes_from_the_product(field):
    done, fixed, outcome = _repair({field: "something else"})

    assert done.scene[field] == SCENE[field]
    assert (fixed, outcome) == ({("price_matches", "rules")}, "verified")


def test_without_a_price_of_the_product_nothing_is_made_up():
    product = SimpleNamespace(**{**vars(PRODUCT), "price": None})

    assert not _repair({}, product=product)[0].changed


@pytest.mark.parametrize(
    ("words", "right"),
    [("Save 50% today", "Save 33% today"), ("৫০% ছাড়", "৩৩% ছাড়"), ("Now 50% off, 1000 taka", "Now 33% off, 1000 taka")],
)
@pytest.mark.parametrize("field", ["headline", "badge"])
def test_a_wrong_discount_is_worked_out_again_and_the_other_words_stay(words, right, field):
    done, fixed, outcome = _repair({field: words})

    assert done.scene[field] == unicodedata.normalize("NFC", right)
    assert ("offer_maths", "rules") in fixed
    assert outcome == "verified"


def test_a_claim_without_support_gives_way_to_words_from_the_facts():
    done, fixed, outcome = _repair({"headline": "The best oil, guaranteed"})

    assert (done.scene["headline"], done.scene["tagline"]) == ("Cold pressed oil", "Cold pressed")
    assert (fixed, outcome) == ({("claims_supported", "rules")}, "verified")


def test_the_writer_of_new_words_is_named():
    words = replace(WORDS, source="groq")

    done, fixed, _ = _repair({"headline": "The best oil", "copy_source": "you"}, words=words)

    assert fixed == {("claims_supported", "groq")}
    assert done.scene["copy_source"] == "mixed"


def test_an_added_text_with_a_claim_is_hidden_and_not_thrown_away():
    extras = [{"id": "a", "text": "Since 1000", "x": 55, "y": 8}, {"id": "b", "text": "Guaranteed", "x": 55, "y": 14}]

    done, _, outcome = _repair({"layout": {"extras": extras}})

    assert done.scene["layout"]["extras"] == [extras[0], {**extras[1], "hidden": True}]
    assert outcome == "verified"


def test_the_brand_and_its_contact_are_the_ones_of_today():
    brand = SimpleNamespace(**{**vars(BRAND), "whatsapp": "01711223344", "logo_path": "brands/new.png"})

    done, fixed, outcome = _repair({"brand_name": "Old", "contact": "Old page"}, brand=brand)

    assert (done.scene["brand_name"], done.scene["contact"]) == ("Shonar Gram", "WhatsApp 01711223344")
    assert done.scene["logo_key"] == "brands/new.png"
    assert outcome == "verified"
    assert {rule for rule, _ in fixed} >= {"brand_name_matches", "logo_matches"}


@pytest.mark.parametrize("piece", ["headline", "tagline"])
def test_words_nobody_can_read_get_a_colour_that_can_be_read(piece):
    done, fixed, outcome = _repair({"layout": {piece: {"color": "#1d4a37", "x": 50}}})

    assert done.scene["layout"][piece] == {"color": "#ffffff", "x": 50}
    assert (fixed, outcome) == ({("text_contrast", "rules")}, "verified")


def test_the_words_on_a_button_and_an_added_text_too():
    extras = [
        {"id": "a", "text": "Hidden", "hidden": True},
        {"id": "b", "text": "New", "x": 55, "y": 10, "color": "#1d4a37"},
    ]
    layout = {"button": {"color": "#eeeeee", "fill": "#ffffff"}, "extras": extras}

    done, _, outcome = _repair({"layout": layout})

    assert done.scene["layout"]["button"] == {"color": "#000000", "fill": "#ffffff"}
    assert [one.get("color") for one in done.scene["layout"]["extras"]] == [None, "#ffffff"]
    assert outcome == "verified"


def test_words_on_the_product_move_beside_it():
    done, fixed, _ = _repair({"layout": {"tagline": {"x": 5, "y": 30, "color": "#ffffff"}}})

    place = done.scene["layout"]["tagline"]
    assert (place["color"], (place["x"], place["y"]) != (5, 30)) == ("#ffffff", True)
    assert ("text_off_product", "rules") in fixed


def test_words_over_the_edge_are_moved_inside():
    done, fixed, _ = _repair({"layout": {"extras": [{"id": "a", "text": "New here", "x": 60, "y": 93}]}})

    assert ("safe_zone", "rules") in fixed
    assert done.scene["layout"]["extras"][0]["y"] < 93


def test_small_letters_get_bigger():
    done, fixed, _ = _repair(
        {"layout": {"tagline": {"fs": 1}, "extras": [{"id": "a", "text": "New", "x": 55, "y": 10, "fs": 1}]}}
    )

    assert "fs" not in done.scene["layout"]["tagline"]
    assert done.scene["layout"]["extras"][0]["fs"] > 1
    assert ("text_size", "rules") in fixed


def test_only_the_wanted_rules_are_fixed():
    done, fixed, outcome = _repair({"price": "৳1", "brand_name": "Old"}, rules={"brand_name_matches"})

    assert (done.scene["brand_name"], done.scene["price"]) == ("Shonar Gram", "৳1")
    assert (fixed, outcome) == ({("brand_name_matches", "rules")}, "issue_found")


def test_what_cannot_be_fixed_stays_found():
    done, fixed, outcome = _repair({}, offer_ends_on=date(2026, 1, 1), today=date(2027, 1, 1))

    assert (done.changed, fixed, outcome) == (False, set(), "issue_found")


def test_a_second_repair_changes_nothing():
    broken = {"price": "৳1", "headline": "Best oil, 50% off", "layout": {"tagline": {"color": "#1d4a37"}}}
    first, _, outcome = _repair(broken)

    again, fixed, _ = _repair(first.scene)

    assert outcome == "verified"
    assert (again.scene, again.changed, fixed) == (first.scene, False, set())


def test_the_new_photo_of_the_product_takes_the_place_of_the_old_one():
    done, fixed, outcome = _repair({"photo_key": "products/old.png"})

    assert done.scene == SCENE  # nothing else of the ad changed
    assert (fixed, outcome) == ({("photo_unchanged", "rules")}, "verified")


@pytest.mark.parametrize(
    ("photo", "now"), [("products/old.png", "cutouts/new.png"), ("products/abc.png", "cutouts/new.png"), (None, None)]
)
def test_a_cutout_is_replaced_by_the_one_of_today_or_by_the_photo_itself(photo, now):
    product = SimpleNamespace(**vars(PRODUCT), cutout_path=now)
    broken = {"photo_key": photo or "products/old.png", "cutout_key": "cutouts/old.png"}

    done, fixed, _ = _repair(broken, product=product, picture=None)

    assert (done.scene["photo_key"], done.scene.get("cutout_key")) == ("products/abc.png", now)
    assert fixed == {("photo_unchanged", "rules")}


def test_an_ad_with_the_whole_photo_does_not_get_a_cutout():
    product = SimpleNamespace(**vars(PRODUCT), cutout_path="cutouts/new.png")

    done, _, _ = _repair({"photo_key": "products/old.png"}, product=product)

    assert not done.scene.get("cutout_key")


@pytest.mark.parametrize("state", [{"photo_is_stored": False}, {"photo_is_readable": False}])
def test_a_photo_that_is_gone_or_damaged_has_to_be_uploaded_again(state):
    done, fixed, outcome = _repair({}, **state)

    assert (done.changed, fixed, outcome) == (False, set(), "issue_found")


def _with_saved_picture(look):
    """A repair of an ad whose saved picture looks like this, while a new drawing is fine."""
    saved = replace(measure_scene(SCENE, _Photos()), look=look)

    def see(scene):
        return _context({}, picture=saved) if scene == SCENE else _context(scene)

    return repair(SCENE, Judge(see, RULES, draw=_context))


@pytest.mark.parametrize(
    "look", [ProductLook(squares=100, compared=80, different=9, largest=90), ProductLook(has_picture=False)]
)
def test_a_wrong_picture_is_drawn_again_from_the_same_scene(look):
    done = _with_saved_picture(look)

    assert (done.changed, done.scene) == (True, SCENE)
    assert [(one.rule, one.fixed_by) for one in done.fixed] == [("product_pixels", "rules")]
    assert overall(done.findings) == "verified"


def test_a_picture_that_is_fine_is_not_drawn_again():
    assert not _with_saved_picture(ProductLook(squares=100, compared=80)).changed


def test_a_new_drawing_that_is_wrong_too_is_not_kept():
    bad = replace(measure_scene(SCENE, _Photos()), look=ProductLook(squares=100, compared=80, different=9, largest=90))

    def see(scene):
        return _context(scene, picture=bad)

    done = repair(SCENE, Judge(see, RULES, draw=see))

    assert (done.changed, done.fixed) == (False, ())


# --- with rules made for the test ---


class _Counter:
    """Finds a problem until the scene's number is high enough; each fix adds one."""

    tier, code = 1, "price_matches"

    def __init__(self, goal, step=1):
        self.goal, self.step, self.calls = goal, step, 0

    def applies(self, ctx):
        return True

    def check(self, ctx):
        missing = max(self.goal - ctx.scene["number"], 0)
        return [Finding("price", "issue_found", None, "low")] * missing or [Finding("price", "verified", None, "fine")]

    def fix(self, ctx):
        self.calls += 1
        return {"number": ctx.scene["number"] + self.step}


def _look(scene):
    return RuleContext(scene, PRODUCT, BRAND, photo_is_stored=True)


def test_it_stops_after_two_rounds():
    rule = _Counter(goal=5)

    done = repair({"number": 0}, Judge(_look, RULES, (rule,)))

    assert (MAX_ROUNDS, rule.calls, done.scene["number"]) == (2, 2, 2)
    assert overall(done.findings) == "issue_found"


def test_a_fix_that_does_not_help_is_not_kept():
    done = repair({"number": 0}, Judge(_look, RULES, (_Counter(goal=1, step=-1),)))

    assert (done.scene, done.changed, done.fixed) == ({"number": 0}, False, ())


def test_which_rules_can_repair():
    fixable = {rule.code for rule in REGISTRY if isinstance(rule, FixableRule)}

    others = {"offer_running", "words_read_back", "ai_opinion"}
    assert {rule.code for rule in REGISTRY} - fixable == others
    assert run_rules(_context({}), RULES)  # a fixable rule still checks


# --- who writes, and ads made from a suggestion ---


def test_new_words_are_asked_for_once_and_only_when_needed():
    asked = []

    def write():
        asked.append(1)
        return replace(WORDS, source="gemini")

    judge = Judge(lambda scene: _context(scene, words=None), RULES)

    assert repair({**SCENE, "price": "৳1"}, judge, write=write).fixed[0].fixed_by == "rules"
    assert asked == []
    done = repair({**SCENE, "headline": "The best oil", "tagline": "Guaranteed"}, judge, write=write)
    assert ({one.fixed_by for one in done.fixed}, asked) == ({"gemini"}, [1])


def test_new_words_that_do_not_help_are_not_used():
    words = NewWords({**WORDS.texts, "headline": "The cheapest oil"}, "groq")

    done, fixed, outcome = _repair({"headline": "The best oil"}, words=words)

    assert (done.changed, fixed, outcome) == (False, set(), "issue_found")


def test_an_ad_from_a_suggestion_is_repaired_too():
    brief = replace(BRIEF, facts=facts_from_product(PRODUCT, BRAND))
    plan = make_plan(AiRouter({}, {}), brief)[0]
    good = variant_scene(plan, 0, PRODUCT, BRAND, copy_source="basic")
    ground = good["design"]["colors"]["background"]
    broken = {"badge": "70% off", "layout": {"panel": False, "headline": {"color": ground}}}

    done, fixed, outcome = _repair({**good, "logo_key": None, **broken})

    assert done.scene["badge"] == "33% off"
    assert done.scene["layout"]["headline"]["color"] in ("#ffffff", "#000000")
    assert {("offer_maths", "rules"), ("text_contrast", "rules")} <= fixed
    assert outcome == "verified"
