"""The readability rules: what each finds on a measured picture, and what the renderer measures (P6-02)."""

import io
from dataclasses import replace
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

from app.domain.catalog import AdSize
from app.domain.check_rules import RULES
from app.domain.readability import Area, MeasuredAd, TextSpot
from app.rendering.render import measure, render
from app.rendering.scene import SIZES, TEMPLATES, AdScene
from app.verification.rules import RuleContext, run_rules
from app.verification.rules.readability import SMALLEST

SPOT = TextSpot("headline", Area(10, 20, 60, 30), pixels=60, bold=True, contrast=9.0, unevenness=0.02, on_shape=False)
AD = MeasuredAd(AdSize.IG, (SPOT,), product=Area(0, 50, 100, 90), safe=Area(4, 4, 96, 96))
QUALITY = [rule for rule in RULES if rule.module == "quality"]


def _found(measured, **more):
    """The findings of the readability rules by rule."""
    product = SimpleNamespace(
        name="Oil", price=None, original_price=None, currency="BDT", unit="", key_features=[], allowed_claims=[],
        specs={}, image_path="a.png",
    )  # fmt: skip
    context = RuleContext({}, product, SimpleNamespace(name="B", tone_notes=""), True, picture=measured, **more)
    return {one.rule: one for one in run_rules(context, RULES) if one.module == "quality"}


def _with(**changes):
    return replace(AD, texts=(replace(SPOT, **changes),))


def test_a_readable_ad_has_one_good_result_per_rule():
    found = _found(AD)

    assert list(found) == [rule.code for rule in QUALITY]
    assert {one.result for one in found.values()} == {"verified"}
    assert len({one.code for one in found.values()}) == len(QUALITY)


def test_only_the_contrast_blocks():
    assert [rule.code for rule in QUALITY if rule.blocking] == ["text_contrast"]


@pytest.mark.parametrize(
    ("contrast", "piece", "bold", "result"),
    [
        (4.5, "tagline", False, "verified"),
        (4.49, "tagline", False, "issue_found"),
        (3.0, "price", True, "verified"),  # the large, bold pieces
        (2.99, "price", True, "issue_found"),
        (3.5, "button", True, "verified"),
        (3.5, "headline", True, "verified"),
        (3.5, "contact", True, "issue_found"),  # bold, but small
    ],
)
def test_the_contrast_follows_wcag(contrast, piece, bold, result):
    found = _found(_with(contrast=contrast, piece=piece, bold=bold))["text_contrast"]

    assert found.result == result
    if result == "issue_found":
        assert found.severity == "critical"
        assert found.values["pieces"] == [piece]
        assert found.evidence[piece]["contrast"] == contrast


@pytest.mark.parametrize("size", list(AdSize))
def test_small_letters_depend_on_the_format(size):
    limit = SMALLEST[size]
    fine = replace(AD, size=size, texts=(replace(SPOT, pixels=limit),))
    small = replace(AD, size=size, texts=(replace(SPOT, pixels=limit - 1),))

    assert _found(fine)["text_size"].result == "verified"
    assert _found(small)["text_size"].result == "issue_found"


def test_a_busy_background_counts_only_where_words_stand_on_it():
    assert _found(_with(unevenness=0.3))["calm_background"].result == "issue_found"
    assert _found(_with(unevenness=0.3, on_shape=True))["calm_background"].result == "verified"


@pytest.mark.parametrize(
    ("product", "result"),
    [(Area(0, 50, 100, 90), "verified"), (Area(0, 29.5, 100, 90), "verified"), (Area(0, 25, 100, 90), "issue_found"),
     (None, "verified")],
)  # fmt: skip
def test_words_on_the_product(product, result):
    assert _found(replace(AD, product=product))["text_off_product"].result == result


@pytest.mark.parametrize(
    ("box", "result"),
    [(Area(4, 4, 96, 96), "verified"), (Area(3.8, 20, 60, 30), "verified"), (Area(1, 20, 60, 30), "issue_found"),
     (Area(10, 90, 60, 99), "issue_found")],
)  # fmt: skip
def test_words_outside_the_safe_zone(box, result):
    assert _found(_with(box=box))["safe_zone"].result == result


def test_too_many_words():
    assert _found(_with(box=Area(10, 10, 60, 50)))["text_share"].result == "verified"  # exactly 20%
    found = _found(_with(box=Area(10, 10, 60, 51)))["text_share"]
    assert (found.result, found.values["percent"]) == ("issue_found", 20.5)


def test_an_ad_that_cannot_be_drawn_is_never_verified():
    found = _found(None, could_draw=False)

    assert list(found) == ["text_contrast"]
    assert (found["text_contrast"].result, found["text_contrast"].blocking) == ("cannot_verify", True)


def test_callers_without_a_picture_get_no_readability_results():
    assert _found(None) == {}


# --- what the renderer measures --------------------------------------------------------------------------------------


def _png(colour, *, stripes=None):
    picture = Image.new("RGB", (400, 400), colour)
    if stripes:
        draw = ImageDraw.Draw(picture)
        for x in range(0, 400, 40):
            draw.rectangle((x, 0, x + 19, 400), fill=stripes)
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def _scene(**more):
    words = {"headline": "Pure mustard oil", "tagline": "Cold pressed", "cta": "Order now", "price": "৳1,299"}
    return AdScene(**{**words, "brand_name": "B", "photo": _png("#808080"), **more})


def _spots(scene):
    return {one.piece: one for one in measure(scene).texts}


@pytest.mark.parametrize("template", list(TEMPLATES))
@pytest.mark.parametrize("size", list(SIZES))
def test_the_standard_ads_are_readable(size, template):
    found = _found(measure(_scene(size=size, template=template, unit="500 g", original_price="৳1,499")))

    bad = {rule for rule, one in found.items() if one.result != "verified"}
    assert bad == ({"safe_zone"} if size == AdSize.STORY else set())  # the old story has its button under the controls


def test_words_in_the_colour_of_the_ground_are_found():
    spots = _spots(_scene(layout={"headline": {"color": "#1d4a37"}}))

    assert spots["headline"].contrast == pytest.approx(1, abs=0.05)
    assert spots["tagline"].contrast > 4.5


def test_the_shape_of_a_button_is_what_counts_for_its_words():
    button = _spots(_scene(layout={"button": {"color": "#ffffff", "fill": "#fefefe"}}))["button"]

    assert button.on_shape
    assert button.contrast < 1.1


def test_stripes_behind_words_are_uneven_and_a_plain_ground_is_not():
    bare = {"panel": False}
    plain = _spots(_scene(background=_png("#223344"), layout=bare))["headline"]
    striped = _spots(_scene(background=_png("#000000", stripes="#ffffff"), layout=bare))["headline"]

    assert plain.unevenness < 0.01
    assert striped.unevenness > 0.3


def test_hidden_pieces_are_not_measured_and_added_texts_are():
    layout = {"tagline": {"hidden": True}, "extras": [{"text": "Free gift", "x": 50, "y": 90, "w": 40, "fs": 1.0}]}
    spots = _spots(_scene(layout=layout))

    assert "tagline" not in spots
    assert spots["extra text 1"].pixels == 12


def test_the_product_is_its_photo_box_or_nothing_when_hidden():
    assert measure(_scene()).product == Area(0, 0, 44, 100)
    assert measure(_scene(layout={"photo": {"hidden": True}})).product is None


def test_measuring_does_not_change_the_picture():
    scene = _scene()
    before = render(scene).png
    measure(scene)

    assert render(scene).png == before
