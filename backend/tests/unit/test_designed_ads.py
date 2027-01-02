"""Ads drawn from the playbook's arrangements: every piece in its slot, words that can be read, and the product (P5-11).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (UT-RND-022 to 028, UT-PLAN-011).
"""

import io
import json
from decimal import Decimal
from itertools import combinations
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

from app.ai.planner.inputs import PlanInput
from app.ai.planner.plan import make_plan
from app.ai.planner.scene import shown_slots, variant_scene
from app.ai.playbook.loader import load_playbook
from app.ai.playbook.model import Slot
from app.ai.router import AiRouter
from app.domain.ads import SceneError
from app.domain.catalog import AdSize, GoalId, Language, SegmentId
from app.domain.grounding import facts_from_product
from app.domain.palette import Palette, contrast, derive_palette
from app.rendering.compositor import Design, DesignedScene, compose, render_design
from app.rendering.drawing import preview_scene, render_scene
from app.rendering.result import WarningCode
from app.rendering.scene import SIZES
from tests.support.goldens import assert_matches_golden
from tests.unit.test_golden_images import LOGO, PHOTO

PLAYBOOK = load_playbook()
ARCHETYPES = {one.id: one for one in PLAYBOOK.archetypes}
LOOKS = {one.id: one for one in PLAYBOOK.looks}
FONTS = {one.id: one for one in PLAYBOOK.type_pairs}
DARK_ON_LIGHT = Palette(background="#fbf1e0", surface="#efe4d2", text="#2b1a10", accent="#a63a26", on_accent="#ffffff")
READABLE = 4.5

ENGLISH = {
    "headline": "Pure mustard oil",
    "tagline": "Cold pressed in Bogura",
    "cta": "Order now",
    "price": "৳1,299",
    "original_price": "৳1,499",
    "unit": "1 L",
    "badge": "13% off",
    "contact": "WhatsApp +8801711223344",
}
BANGLA = {
    "headline": "খাঁটি সরিষার তেল, ঘানিতে ভাঙা",
    "tagline": "বগুড়ার ঘানি থেকে একই সপ্তাহে",
    "cta": "এখনই অর্ডার করুন",
    "price": "৳১,২৯৯",
    "original_price": "৳১,৪৯৯",
    "unit": "১ লিটার",
    "badge": "১৩% ছাড়",
    "contact": "WhatsApp +8801711223344",
}


def _png(picture):
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def _solid(colour, size=(600, 600)):
    return _png(Image.new("RGB", size, colour))


def _cutout():
    """A red block in the middle of a clear picture."""
    picture = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
    ImageDraw.Draw(picture).rectangle((300, 200, 599, 799), fill=(200, 20, 20, 255))
    return _png(picture)


def _scene(archetype="hero_product", size=AdSize.FB, *, palette=DARK_ON_LIGHT, fonts="clear", shown=None, **changes):
    design = Design(ARCHETYPES[archetype], FONTS[fonts], palette, frozenset(Slot if shown is None else shown))
    given = {**ENGLISH, "brand_name": "Shonar Gram", "photo": PHOTO, "logo": LOGO, **changes}
    return DesignedScene(design=design, size=size, **given)


def _picture(scene):
    return Image.open(io.BytesIO(render_design(scene).png)).convert("RGB")


def _place(scene, slot):
    """Left, top, right and bottom of a slot in the finished picture."""
    width, height, _ = SIZES[scene.size]
    box = scene.design.archetype.layouts[scene.size][slot]
    return box.x / 100 * width, box.y / 100 * height, (box.x + box.w) / 100 * width, (box.y + box.h) / 100 * height


def _near(pixel, colour):
    return max(abs(one - other) for one, other in zip(pixel, colour, strict=True)) <= 6


def _hex(pixel):
    return "#{:02x}{:02x}{:02x}".format(*pixel)


# --- UT-RND-022: golden pictures ------------------------------------------------------------------------------------


@pytest.mark.parametrize("size", list(AdSize))
@pytest.mark.parametrize("archetype", list(ARCHETYPES))
def test_every_arrangement_matches_its_golden(archetype, size):
    number = list(ARCHETYPES).index(archetype)
    look = PLAYBOOK.looks[number % len(PLAYBOOK.looks)]
    palette = derive_palette(look.swatches, PLAYBOOK.palette_rules)

    drawn = _picture(_scene(archetype, size, palette=palette, fonts=look.type_pairs[0]))

    assert_matches_golden(f"design-{archetype}-{size}", drawn)


def test_a_bangla_ad_with_a_cutout_on_a_picture_matches_its_golden():
    from app.rendering.backgrounds import load_background

    scene = _scene(
        "hero_product",
        AdSize.IG,
        **{**BANGLA, "photo": _cutout(), "background": load_background("tricolour-brush")},
        fonts="warm",
    )

    assert_matches_golden("design-cutout-on-a-picture-bn", _picture(scene))


# --- UT-RND-023: the slots hold the words ---------------------------------------------------------------------------


@pytest.mark.parametrize("words", [ENGLISH, BANGLA], ids=["en", "bn"])
@pytest.mark.parametrize("size", list(AdSize))
@pytest.mark.parametrize("archetype", list(ARCHETYPES))
def test_the_words_stay_in_their_slots_and_are_whole(archetype, size, words):
    scene = _scene(archetype, size, **words)
    page = compose(scene)
    scale = page.width / SIZES[size][0]

    assert set(page.words) == set(Slot) - {Slot.PHOTO, Slot.LOGO}
    for slot, piece in page.words.items():
        left, top, right, bottom = (edge * scale for edge in _place(scene, slot))
        assert left - 1 <= piece.box[0] <= piece.box[2] <= right + 1, slot
        assert top - 2 * scale <= piece.box[1] <= piece.box[3] <= bottom + 2 * scale, slot
        assert not any(line.text.endswith("...") for line in piece.lines), slot
    for (one, a), (two, b) in combinations(page.words.items(), 2):
        apart = a.box[2] <= b.box[0] or b.box[2] <= a.box[0] or a.box[3] <= b.box[1] or b.box[3] <= a.box[1]
        assert apart, (one, two)


@pytest.mark.parametrize("size", list(AdSize))
@pytest.mark.parametrize("archetype", list(ARCHETYPES))
def test_a_long_price_gets_smaller_and_is_never_shortened(archetype, size):
    scene = _scene(archetype, size, price="৳12,345,678.50", original_price="৳22,345,678.50", unit="carton of 48")
    page = compose(scene)
    piece = page.words[Slot.PRICE]
    left, _, right, _ = (edge * page.width / SIZES[size][0] for edge in _place(scene, Slot.PRICE))

    assert {line.text for line in piece.lines} == {"৳12,345,678.50", "৳22,345,678.50", "carton of 48"}
    assert left - 1 <= piece.box[0]
    assert piece.box[2] <= right + 1


@pytest.mark.parametrize("fonts", list(FONTS))
def test_the_high_marks_of_a_bangla_line_stay_below_the_piece_above(fonts):
    scene = _scene(size=AdSize.IG, fonts=fonts, headline="খাঁটি তেল")
    page = compose(scene)
    [line] = page.words[Slot.HEADLINE].lines
    alone = Image.new("RGB", (page.width, page.height), "white")
    line.font.draw_centred(ImageDraw.Draw(alone), (line.x, line.middle), line.text, "black")
    ink_top = Image.eval(alone.convert("L"), lambda value: 255 - value).getbbox()[1]

    assert ink_top >= _place(scene, Slot.HEADLINE)[1] * page.width / SIZES[AdSize.IG][0] - 1


def test_centred_arrangements_centre_their_words():
    scene = _scene("frame", AdSize.IG, headline="Oil")
    page = compose(scene)
    left, _, right, _ = (edge * page.width / SIZES[AdSize.IG][0] for edge in _place(scene, Slot.HEADLINE))
    box = page.words[Slot.HEADLINE].box

    assert (box[0] + box[2]) / 2 == pytest.approx((left + right) / 2, abs=2)


def test_pieces_without_words_or_that_the_goal_leaves_out_are_not_drawn():
    without = compose(_scene(tagline="", badge="", contact=" "))
    left_out = compose(_scene(shown={Slot.PHOTO, Slot.HEADLINE, Slot.PRICE, Slot.BUTTON}))

    assert set(without.words) == set(left_out.words) == {Slot.HEADLINE, Slot.PRICE, Slot.BUTTON}


# --- UT-RND-024: the scrim --------------------------------------------------------------------------------------------


def _beside(scene, slot):
    """The backdrop just before the first letter of a piece, at a few heights."""
    page, picture = compose(scene), _picture(scene)
    scale = page.width / picture.width
    left, top, _, bottom = (edge / scale for edge in page.words[slot].box)
    return [picture.getpixel((round(left) - 3, round(top + (bottom - top) * part))) for part in (0.25, 0.5, 0.75)]


@pytest.mark.parametrize("slot", [Slot.HEADLINE, Slot.TAGLINE, Slot.PRICE, Slot.CONTACT])
@pytest.mark.parametrize("colour", ["#101010", "#777777", "#2b1a10"])
def test_words_on_a_picture_that_is_too_close_get_a_scrim(slot, colour):
    scene = _scene(background=_solid(colour))
    ink = compose(scene).words[slot].lines[0].ink

    assert contrast(colour, ink) < READABLE
    assert all(contrast(_hex(pixel), ink) >= READABLE for pixel in _beside(scene, slot))


def test_a_scrim_measures_the_place_and_not_the_average():
    striped = Image.new("RGB", (1200, 630), "white")
    ImageDraw.Draw(striped).rectangle((0, 180, 1200, 230), fill="#201008")  # a dark band behind the headline
    page = compose(_scene(background=_png(striped)))

    assert page.scrims == [Slot.HEADLINE]


def test_there_is_no_scrim_where_the_words_can_be_read():
    assert compose(_scene()).scrims == []
    assert compose(_scene(background=_solid("#ffffff"))).scrims == []
    for look in LOOKS.values():
        palette = derive_palette(look.swatches, PLAYBOOK.palette_rules)
        assert [compose(_scene(name, palette=palette)).scrims for name in ARCHETYPES] == [[]] * len(ARCHETYPES)


def test_the_seller_can_turn_the_scrim_off_and_a_colour_of_their_own_gets_one():
    assert compose(_scene(background=_solid("#101010"), layout={"panel": False})).scrims == []

    own = _scene(layout={"headline": {"color": "#fbf1e0"}})  # the colour of the ground
    assert compose(own).scrims == [Slot.HEADLINE]
    assert all(contrast(_hex(pixel), "#fbf1e0") >= READABLE for pixel in _beside(own, Slot.HEADLINE))


def test_a_scrim_never_covers_the_product():
    dark = _scene("split_screen", photo=_solid("#c81414"), background=_solid("#101010"))
    page, picture = compose(dark), _picture(dark)
    left, top, right, bottom = (round(edge) for edge in _place(dark, Slot.PHOTO))

    assert page.scrims
    inside = picture.crop((left, top, right - 4, bottom))  # the last pixels meet the backdrop when it is scaled down
    assert inside.getcolors() == [(inside.width * inside.height, (200, 20, 20))]


# --- UT-RND-025 and 026: the product ----------------------------------------------------------------------------------


def test_a_free_standing_photo_has_a_shadow_under_it_and_one_at_the_edge_has_none():
    scene = _scene(photo=_solid("#ffffff"))
    left, _, right, bottom = _place(scene, Slot.PHOTO)
    picture = _picture(scene)
    under = [picture.getpixel((round((left + right) / 2), round(bottom) + step)) for step in (3, 30)]

    assert sum(under[0]) < sum(under[1]) - 60
    assert _hex(under[1]) == DARK_ON_LIGHT.background

    flush = _scene("split_screen", AdSize.IG, photo=_solid("#ffffff"))
    below = _picture(flush).getpixel((SIZES[AdSize.IG][0] // 2, round(_place(flush, Slot.PHOTO)[3]) + 3))
    assert _hex(below) == DARK_ON_LIGHT.background


def test_a_cutout_is_shown_whole_with_a_soft_edge_and_a_shadow_where_it_stands():
    photo = _cutout()
    scene = _scene(photo=photo)
    left, top, right, bottom = (round(edge) for edge in _place(scene, Slot.PHOTO))
    picture = _picture(scene)

    assert _hex(picture.getpixel((left + 5, top + 5))) == DARK_ON_LIGHT.background  # clear parts stay clear
    middle = (top + bottom) // 2
    row = [picture.getpixel((x, middle)) for x in range(left, right)]
    red = [pixel for pixel in row if _near(pixel, (200, 20, 20))]
    between = [pixel for pixel in row if not _near(pixel, (200, 20, 20)) and not _near(pixel, (0xFB, 0xF1, 0xE0))]
    height = bottom - top
    assert len(red) == pytest.approx(height / 2, abs=6)  # the block is half as wide as high, and fills the box
    assert 2 <= len(between) <= 8  # one to four pixels on each side; a hard edge would have none
    assert sum(picture.getpixel((left + (right - left) // 2, bottom + 2))) < sum((0xFB, 0xF1, 0xE0)) - 60
    assert photo == _cutout()


def test_a_clear_format_without_clear_parts_is_a_normal_photo():
    opaque = _png(Image.new("RGBA", (600, 300), (200, 20, 20, 255)))
    scene = _scene(photo=opaque)
    left, top, right, bottom = (round(edge) for edge in _place(scene, Slot.PHOTO))
    picture = _picture(scene)

    corners = {picture.getpixel(place) for place in ((left + 3, top + 3), (right - 4, bottom - 4))}
    assert corners == {(200, 20, 20)}


# --- UT-RND-027: the seller's changes and damaged pictures ------------------------------------------------------------


def test_the_sellers_own_placement_works_on_an_arrangement():
    layout = {
        "headline": {"x": 95, "y": 95, "color": "#a63a26"},
        "price": {"hidden": True},
        "button": {"fill": "#112233"},
        "bg_color": "#ffffff",
        "extras": [{"text": "Free gift", "x": 5, "y": 5, "w": 20, "fs": 2}],
    }
    scene = _scene(layout=layout)
    page, picture = compose(scene), _picture(scene)

    assert Slot.PRICE not in page.words
    assert page.words[Slot.HEADLINE].lines[0].ink == "#a63a26"
    assert page.words[Slot.HEADLINE].box[2] <= page.width
    assert page.words[Slot.HEADLINE].box[3] <= page.height
    assert picture.getpixel((2, 2)) == (255, 255, 255)
    assert (0x11, 0x22, 0x33) in {colour for _, colour in picture.getcolors(1 << 24)}
    assert render_design(scene).png != render_design(_scene(layout={**layout, "extras": []})).png


@pytest.mark.tc("REG-045")
def test_a_hidden_added_text_is_not_drawn_on_an_arrangement():
    added = {"text": "Free gift", "x": 5, "y": 5, "w": 20, "fs": 2}
    alone, hidden = (_scene(layout={"extras": extras}) for extras in ([], [{**added, "hidden": True}]))
    assert render_design(hidden).png == render_design(alone).png


def test_damaged_pictures_are_named_and_the_ad_is_drawn():
    result = render_design(_scene(photo=b"junk", logo=b"junk", background=b"junk"))

    assert {warning.code for warning in result.warnings} == set(WarningCode)
    assert Image.open(io.BytesIO(result.png)).size == SIZES[AdSize.FB][:2]


def test_the_same_scene_gives_the_same_bytes_and_a_preview_is_smaller():
    scene = _scene(photo=_cutout(), background=_solid("#777777"))

    first, second = render_design(scene), render_design(scene)
    assert first.png == second.png
    assert max(Image.open(io.BytesIO(render_design(scene, max_side=600).png)).size) == 600


# --- UT-RND-028: from a stored scene to the picture -------------------------------------------------------------------

PRODUCT = SimpleNamespace(
    id=1,
    name="Mustard oil",
    price=Decimal(1299),
    original_price=Decimal(1499),
    currency="BDT",
    unit="1 L",
    key_features=["Cold pressed"],
    allowed_claims=[],
    description=None,
    specs={},
    image_path="photo",
)
BRAND = SimpleNamespace(
    name="Shonar Gram", logo_path=None, tone_notes="", whatsapp="+8801711223344", page_name="Shonar Gram BD"
)


class _Store:
    def get(self, key):
        return PHOTO if key == "photo" else None


def _plan(goal=GoalId.SELL_NOW, size=AdSize.FB, segment=SegmentId.YOUNG_PROFESSIONALS, language=Language.EN):
    from app.ai.planner.inputs import Buyers

    wanted = PlanInput(
        facts=facts_from_product(PRODUCT, BRAND),
        goal=goal,
        buyers=Buyers(segment=segment),
        size=size,
        language=language,
    )
    return make_plan(AiRouter({}, {}), wanted)[0]


def _stored(plan, number=0):
    return json.loads(json.dumps(variant_scene(plan, number, PRODUCT, BRAND, copy_source="basic")))


@pytest.mark.parametrize("language", list(Language))
def test_each_variant_of_a_plan_is_drawn_from_plain_data(language):
    plan = _plan(size=AdSize.IG, language=language)

    pictures = [render_scene(_stored(plan, number), _Store()) for number in range(3)]

    assert len(set(pictures)) == 3
    assert {Image.open(io.BytesIO(picture)).size for picture in pictures} == {(1080, 1080)}
    small = Image.open(io.BytesIO(preview_scene(_stored(plan), _Store())))
    assert small.size == (600, 600)


@pytest.mark.parametrize("change", [{"archetype": "nowhere"}, {"type_pair": "nowhere"}, {"playbook_version": 999}])
def test_a_design_nobody_knows_is_a_clear_error(change):
    scene = _stored(_plan())
    scene["design"].update(change)

    with pytest.raises(SceneError, match="design"):
        render_scene(scene, _Store())


# --- UT-PLAN-011: what a variant shows --------------------------------------------------------------------------------


def test_a_variant_becomes_a_scene_with_its_words_and_choices():
    plan = _plan(GoalId.OFFER, language=Language.BN)
    variant = plan.variants[1]
    scene = _stored(plan, 1)

    assert [scene[name] for name in ("headline", "tagline", "cta", "description", "badge")] == [
        variant.copy_bn.headline,
        variant.copy_bn.tagline,
        variant.copy_bn.cta,
        variant.copy_bn.description,
        variant.copy_bn.badge,
    ]
    assert scene["contact"] == "WhatsApp +8801711223344"
    assert scene["design"]["archetype"] == variant.archetype_id
    assert scene["design"]["colors"] == variant.palette_roles.model_dump()
    assert (scene["size"], scene["language"], scene["photo_key"]) == ("fb", "bn", "photo")
    english = plan.model_copy(update={"language": Language.EN})
    assert _stored(english, 1)["headline"] == variant.copy_en.headline


@pytest.mark.parametrize("goal", PLAYBOOK.goals, ids=lambda goal: goal.id)
def test_a_reader_never_gets_more_texts_than_the_reading_level_allows(goal):
    pictures = {Slot.PHOTO, Slot.LOGO}
    for rule in PLAYBOOK.copy_rules.reading_levels.values():
        shown = shown_slots(goal, frozenset(Slot), rule.text_pieces)

        assert len(set(shown) - pictures) <= rule.text_pieces
        assert set(goal.hierarchy) - set(goal.optional) <= set(shown) <= set(goal.hierarchy)


def test_optional_pieces_go_in_the_order_of_the_goal_and_empty_ones_take_no_place():
    offer = next(goal for goal in PLAYBOOK.goals if goal.id == "offer")
    everything = frozenset(Slot)

    assert Slot.TAGLINE not in shown_slots(offer, everything, 4)
    assert Slot.BADGE in shown_slots(offer, everything, 4)
    assert Slot.TAGLINE in shown_slots(offer, everything - {Slot.BADGE}, 4)


def test_without_a_number_the_page_is_the_contact_and_without_both_there_is_none():
    plan = _plan(GoalId.MESSAGES)
    page = SimpleNamespace(**{**vars(BRAND), "whatsapp": None})
    nothing = SimpleNamespace(name="Shonar Gram", logo_path=None)

    assert variant_scene(plan, 0, PRODUCT, page, copy_source="basic")["contact"] == "Shonar Gram BD"
    scene = variant_scene(plan, 0, PRODUCT, nothing, copy_source="basic")
    assert scene["contact"] == ""
    assert "contact" not in scene["design"]["slots"]
