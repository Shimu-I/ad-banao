"""What stands behind a designed ad: matching the library, the painter's prompt, and backgrounds drawn by code (P5-13).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (UT-BG-001 to 006).
"""

import io
from dataclasses import replace

import pytest
from PIL import Image

from app.ai.planner.backdrop import painting_prompt, wanted_backdrop
from app.ai.planner.inputs import BrandVoice, Buyers
from app.ai.planner.plan import make_plan
from app.ai.planner.scene import variant_scene
from app.ai.playbook.loader import load_playbook
from app.ai.router import AiRouter, AiTask
from app.domain.backdrops import ColourFamily, LibraryPicture, WantedBackdrop, best_match, colour_family
from app.domain.catalog import AdSize, OccasionId
from app.domain.palette import contrast, derive_palette
from app.providers.vision import shows_unwanted
from app.rendering.backdrop import draw_backdrop
from app.rendering.backgrounds import BACKGROUNDS, LIBRARY, load_background
from app.rendering.drawing import render_scene
from app.rendering.scene import SIZES
from app.storage.local import LocalStorage
from tests.unit.test_designed_ads import BRAND, PRODUCT
from tests.unit.test_golden_images import PHOTO
from tests.unit.test_planner import BRIEF

PLAYBOOK = load_playbook()
PALETTES = {look.id: derive_palette(look.swatches, PLAYBOOK.palette_rules) for look in PLAYBOOK.looks} | {
    occasion.id: derive_palette(("#1f6feb",), PLAYBOOK.palette_rules, occasion.swatches)
    for occasion in PLAYBOOK.occasions
}
LEAVES = LibraryPicture(
    "leaves", dark=False, families=frozenset({ColourFamily.WARM}), looks=("warm",), tags=("autumn",)
)
WANTED = WantedBackdrop(
    look="warm", occasion=None, dark=False, families=frozenset({ColourFamily.WARM}), words=frozenset()
)


def _picture():
    out = io.BytesIO()
    Image.new("RGB", (900, 900), "#dfe7da").save(out, "PNG")
    return out.getvalue()


def _plan(**changes):
    return make_plan(AiRouter({}, {}), replace(BRIEF, **changes))[0]


# --- UT-BG-001: colour families --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("colour", "family"),
    [
        ("#e5243b", ColourFamily.WARM),
        ("#ffd400", ColourFamily.WARM),
        ("#ff69b4", ColourFamily.WARM),
        ("#6b8e3d", ColourFamily.GREEN),
        ("#2ec4b6", ColourFamily.GREEN),
        ("#2563eb", ColourFamily.COOL),
        ("#7c3aed", ColourFamily.COOL),
        ("#808080", None),
        ("#fbf1e0", None),
    ],
)
def test_a_colour_belongs_to_a_family_and_a_grey_or_a_tint_to_none(colour, family):
    assert colour_family(colour) == family


# --- UT-BG-002: the library ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("wanted", "found"),
    [
        (WANTED, True),
        (replace(WANTED, look="other", words=frozenset({"autumn"})), True),
        (replace(WANTED, look="other"), False),  # the right colour alone says little
        (replace(WANTED, dark=True), False),
        (replace(WANTED, families=frozenset({ColourFamily.WARM, ColourFamily.COOL})), False),
        (replace(WANTED, families=frozenset()), True),
        (replace(WANTED, occasion="eid"), False),  # a picture for any day says nothing about Eid
    ],
)
def test_a_picture_fits_in_tone_colour_and_style(wanted, found):
    assert (best_match([LEAVES], wanted) is LEAVES) == found


def test_the_picture_of_the_occasion_is_only_for_it_and_the_best_one_wins():
    eid = replace(LEAVES, key="lanterns", occasions=("eid",))
    both = replace(LEAVES, key="more", tags=("autumn", "paper"))

    assert best_match([LEAVES, eid], replace(WANTED, occasion="eid")) is eid
    assert best_match([eid], WANTED) is None
    assert best_match([LEAVES, both], replace(WANTED, words=frozenset({"autumn", "paper"}))) is both
    assert best_match([LEAVES, both], WANTED) is LEAVES  # the first of equals
    assert best_match([LEAVES, both], WANTED, taken={"leaves"}) is both


def test_the_library_knows_the_looks_and_occasions_of_the_playbook_and_its_pictures_load():
    looks, occasions = {one.id for one in PLAYBOOK.looks}, {one.id for one in PLAYBOOK.occasions}
    assert LIBRARY
    for picture in LIBRARY:
        assert picture.key in BACKGROUNDS
        assert load_background(picture.key)
        assert set(picture.looks) <= looks
        assert set(picture.occasions) <= occasions


def test_the_picture_like_a_flag_is_never_chosen_by_the_app():
    assert "tricolour-brush" in BACKGROUNDS
    assert "tricolour-brush" not in {picture.key for picture in LIBRARY}


def test_what_a_variant_wants_comes_from_its_colours_look_occasion_and_tags():
    wanted = wanted_backdrop(_plan(), 0)
    festive = wanted_backdrop(_plan(occasion=OccasionId.EID), 0)
    own = wanted_backdrop(_plan(brand=BrandVoice(swatches=("#0f5132", "#fff8e7", "#d4a017"))), 0)

    assert wanted.look in {look.id for look in PLAYBOOK.looks}
    assert (wanted.occasion, festive.occasion) == (None, "eid")
    assert "eid" in festive.words
    assert "plain" not in wanted.words  # every fallback says it, so it tells nothing
    assert (own.look, own.dark) == ("", True)
    assert ColourFamily.GREEN in own.families


# --- UT-BG-003: the prompt -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("size", list(AdSize))
def test_the_prompt_leaves_an_empty_surface_where_the_product_goes(size):
    plan = _plan(size=size)
    for number, variant in enumerate(plan.variants):
        prompt = painting_prompt(plan, number)
        box = next(one for one in PLAYBOOK.archetypes if one.id == variant.archetype_id).layouts[size]["photo"]
        side = "left" if box.x + box.w / 2 < 38 else "right" if box.x + box.w / 2 > 62 else "middle"
        assert variant.background.prompt in prompt
        assert "empty surface" in prompt
        assert side in prompt.split("empty surface")[1].split(".")[0]
        assert "no text, no letters" in prompt
        assert "#" not in prompt  # a painter would write the code of a colour into the picture


def test_the_prompt_never_names_the_product_or_its_price():
    plan = _plan(buyers=Buyers(segment="premium_buyers"))

    prompt = painting_prompt(plan, 0).lower()

    assert BRIEF.facts.name.lower() not in prompt
    assert not any(letter.isdigit() for letter in prompt)


# --- UT-BG-004: drawn by code ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("size", list(AdSize))
def test_a_drawn_background_has_the_size_of_the_ad_and_is_the_same_every_time(size):
    drawn = [draw_backdrop(PALETTES["natural"], size, seed) for seed in (1, 1, 2)]

    with Image.open(io.BytesIO(drawn[0])) as picture:
        assert (picture.size, picture.format) == (SIZES[size][:2], "JPEG")
        assert len(picture.convert("RGB").resize((40, 40)).getcolors(1600)) > 20  # not one flat colour
    assert drawn[0] == drawn[1] != drawn[2]


@pytest.mark.parametrize("name", list(PALETTES))
def test_words_can_be_read_anywhere_on_a_drawn_background(name):
    palette = PALETTES[name]
    for seed in range(6):
        with Image.open(io.BytesIO(draw_backdrop(palette, AdSize.FB, seed))) as picture:
            letters = picture.convert("RGB").resize((75, 39), Image.Resampling.BOX)  # squares about as big as a letter
        colours = {"#{:02x}{:02x}{:02x}".format(*pixel) for _, pixel in letters.getcolors(75 * 39)}
        needed = min(contrast(palette.text, ground) for ground in (palette.background, palette.surface))
        assert min(contrast(palette.text, colour) for colour in colours) >= min(needed, 4.5) - 0.15


# --- UT-BG-005: text in a painted picture ----------------------------------------------------------------------------


CLEAR = '{"text": false, "objects": false, "people": false, "flags": false}'
TEXT = CLEAR.replace("false", "true", 1)


class Looker:
    name = "looker"

    def __init__(self, reply):
        self.reply, self.asked = reply, []

    def complete_with_image(self, prompt, image):
        self.asked.append((prompt, image))
        return self.reply


@pytest.mark.parametrize(
    ("reply", "seen"),
    [(TEXT, True), (CLEAR, False), (CLEAR.replace("false", '"maybe"', 1), None), ("I see a wall", None)],
)
def test_an_ai_says_whether_a_picture_has_text_and_a_vague_answer_is_none(reply, seen):
    looker = Looker(reply)

    assert shows_unwanted(AiRouter({AiTask.VISION: [looker]}, {}), _picture()) is seen

    prompt, image = looker.asked[0]
    assert "text" in prompt
    assert image.startswith(b"\xff\xd8")


def test_nobody_to_look_or_a_broken_picture_is_no_answer():
    assert shows_unwanted(AiRouter({}, {}), _picture()) is None
    assert shows_unwanted(AiRouter({AiTask.VISION: [Looker(CLEAR)]}, {}), b"no picture") is None


# --- UT-BG-006: on the ad --------------------------------------------------------------------------------------------


def test_a_variant_is_drawn_on_the_background_it_got(tmp_path):
    storage, plan = LocalStorage(tmp_path), _plan()
    photo = f"products/{'b' * 64}.png"
    storage.put(photo, PHOTO)
    key = f"backgrounds/{'a' * 64}.jpg"
    storage.put(key, draw_backdrop(PALETTES["natural"], plan.size, 1))
    scene = variant_scene(plan, 0, PRODUCT, BRAND, copy_source="basic") | {"photo_key": photo}

    plain, on_a_picture = (render_scene(scene | {"background": one}, storage) for one in (None, f"ai:{key}"))

    assert plain != on_a_picture
