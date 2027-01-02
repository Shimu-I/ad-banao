"""Objects of a background that the app draws itself: lanterns, leaves, garlands and others (P6-11).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (UT-SHP-001 to 006).
"""

import io
import json
from collections import Counter
from dataclasses import replace

import pytest
from PIL import Image, ImageChops

from app.ai.planner.library import SHAPES, shapes_for
from app.ai.planner.scene import variant_scene
from app.ai.planner.spec import BRAND_COLOURS
from app.domain.ads import SceneError
from app.domain.catalog import AdSize
from app.domain.palette import derive_palette
from app.rendering.backdrop import draw_backdrop
from app.rendering.backgrounds import load_background
from app.rendering.compositor import compose, render_design
from app.rendering.drawing import preview_scene, render_scene
from app.rendering.scene import SIZES
from app.rendering.shapes import Shape
from app.storage.local import LocalStorage
from tests.support.goldens import assert_matches_golden
from tests.support.paintings import painting
from tests.unit.test_backdrops import _plan
from tests.unit.test_designed_ads import ARCHETYPES, BRAND, DARK_ON_LIGHT, LOOKS, PLAYBOOK, PRODUCT, _picture, _scene
from tests.unit.test_golden_images import PHOTO

ALL = tuple(Shape)


def _with(scene, *shapes, seed=7):
    return replace(scene, design=replace(scene.design, shapes=shapes, shape_seed=seed))


def _changed(one, other):
    """A mask of the pixels in which two pictures differ."""
    return ImageChops.difference(one, other).convert("L").point(lambda level: 255 if level else 0)


# --- UT-SHP-001: who gets which --------------------------------------------------------------------------------------


def test_every_look_and_occasion_has_shapes_or_plainly_none():
    assert set(SHAPES) == {one.id for one in (*PLAYBOOK.looks, *PLAYBOOK.occasions)}
    assert {name for name, shapes in SHAPES.items() if not shapes} == {"clean_minimal", "bold_pop", "luxury_dark"}
    assert {shape for shapes in SHAPES.values() for shape in shapes} == set(Shape)


def test_the_occasion_decides_before_the_look_and_brand_colours_alone_have_none():
    assert shapes_for("natural", None) == (Shape.LEAVES,)
    assert shapes_for("natural", "eid") == shapes_for(BRAND_COLOURS, "eid") == (Shape.LANTERNS, Shape.MOON)
    assert shapes_for(BRAND_COLOURS, None) == ()


def test_a_planned_ad_keeps_the_names_and_the_seed_of_its_shapes():
    plan = _plan(occasion="eid")
    scenes = [variant_scene(plan, number, PRODUCT, BRAND, copy_source="basic") for number in (0, 0, 1)]
    first, again, second = (scene["design"]["shapes"] for scene in scenes)

    assert first == again == json.loads(json.dumps(first))
    assert first["names"] == ["lanterns", "moon"]
    assert first["seed"] != second["seed"]


def test_a_planned_ad_without_shapes_says_nothing_about_them():
    plan = _plan()
    plain = plan.model_copy(
        update={"variants": tuple(one.model_copy(update={"palette": "clean_minimal"}) for one in plan.variants)}
    )

    assert "shapes" not in variant_scene(plain, 0, PRODUCT, BRAND, copy_source="basic")["design"]


# --- UT-SHP-002: golden pictures -------------------------------------------------------------------------------------


@pytest.mark.parametrize("size", list(AdSize))
@pytest.mark.parametrize("shape", ALL)
def test_every_shape_matches_its_golden(shape, size):
    name = next(name for name, shapes in SHAPES.items() if shape in shapes)
    day = next((one for one in PLAYBOOK.occasions if one.id == name), None)
    look = LOOKS["festive" if day else name]
    palette = derive_palette(look.swatches, PLAYBOOK.palette_rules, day.swatches if day else ())

    drawn = _picture(_with(_scene("quiet_space", size, palette=palette), shape))

    assert_matches_golden(f"shape-{shape}-{size}", drawn)


# --- UT-SHP-003: places ----------------------------------------------------------------------------------------------


def _untouched(scene):
    """Draw with and without all shapes; the shapes must be there, and not in any shown slot or added text."""
    plain, shaped = compose(scene), compose(_with(scene, *ALL))
    changed = _changed(plain.image, shaped.image)
    assert changed.getbbox()
    boxes = [plain.slot_box(slot) for slot in scene.design.shown if plain.shown(slot)]
    boxes += [piece.box for piece in (*plain.words.values(), *plain.extra_words)]
    for left, top, right, bottom in boxes:
        box = max(round(left), 0), max(round(top), 0), min(round(right), plain.width), min(round(bottom), plain.height)
        assert changed.crop(box).getbbox() is None


@pytest.mark.parametrize("size", list(AdSize))
@pytest.mark.parametrize("archetype", list(ARCHETYPES))
def test_shapes_stay_out_of_the_slots_of_every_arrangement(archetype, size):
    _untouched(_scene(archetype, size))


def test_shapes_make_room_for_what_the_seller_moves_and_adds():
    extra = {"text": "Free delivery in Bogura", "x": 5, "y": 2, "w": 60, "fs": 3}
    layout = {"photo": {"x": 0, "y": 60, "w": 50, "h": 40}, "headline": {"x": 4, "y": 20}, "extras": [extra]}

    _untouched(_scene("quiet_space", AdSize.IG, layout=layout))


def test_an_ad_without_any_room_is_drawn_without_shapes():
    scene = _scene("quiet_space", AdSize.IG, layout={"photo": {"x": 0, "y": 0, "w": 100, "h": 100}})

    assert render_design(_with(scene, *ALL)).png == render_design(scene).png


def test_the_moon_is_never_in_the_lower_half():
    full_above = {"photo": {"x": 0, "y": 0, "w": 100, "h": 50}}
    scene = _scene("quiet_space", AdSize.STORY, layout=full_above)

    assert _changed(compose(scene).image, compose(_with(scene, Shape.MOON)).image).getbbox() is None


@pytest.mark.parametrize("shape", ALL)
def test_the_seed_decides_where_they_are(shape):
    scene = _scene("quiet_space", AdSize.STORY)
    first, again, other = (compose(_with(scene, shape, seed=seed)).image for seed in (1, 1, 2))

    assert _changed(first, again).getbbox() is None
    assert _changed(first, other).getbbox()


# --- UT-SHP-004: smooth ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("size", list(AdSize))
@pytest.mark.parametrize("shape", ALL)
def test_edges_have_tones_in_between(shape, size):
    """Colours of the shapes are flat, so many different tones can only come from smooth edges."""
    drawn = _picture(_with(_scene("quiet_space", size), shape))
    plain = _picture(_scene("quiet_space", size))
    mask = _changed(drawn, plain)
    tones = Counter(
        tone for tone, seen in zip(drawn.get_flattened_data(), mask.get_flattened_data(), strict=True) if seen
    )

    assert len(tones) > 40


# --- UT-SHP-005: older ads -------------------------------------------------------------------------------------------


@pytest.fixture
def stored(tmp_path):
    """A storage, and the scene of a planned Eid ad that is drawn from it."""
    storage = LocalStorage(tmp_path)
    photo = f"products/{'b' * 64}.png"
    storage.put(photo, PHOTO)
    scene = variant_scene(_plan(occasion="eid"), 0, PRODUCT, BRAND, copy_source="basic")
    return storage, scene | {"photo_key": photo, "logo_key": None}


def _without_shapes(scene):
    return scene | {"design": {name: value for name, value in scene["design"].items() if name != "shapes"}}


def test_an_ad_from_before_has_no_shapes_and_a_new_one_has(stored):
    storage, scene = stored
    old = _without_shapes(scene)

    assert render_scene(old, storage) != render_scene(scene, storage)
    assert render_scene(old | {"design": old["design"] | {"shapes": {"names": [], "seed": 1}}}, storage) == (
        render_scene(old, storage)
    )
    assert preview_scene(scene, storage) != preview_scene(old, storage)


@pytest.mark.parametrize("shapes", [{"names": ["unicorn"], "seed": 1}, {"names": ["moon"]}, ["moon"], "moon", 3])
def test_shapes_nobody_knows_are_told(stored, shapes):
    storage, scene = stored
    scene["design"]["shapes"] = shapes

    with pytest.raises(SceneError, match="design"):
        render_scene(scene, storage)


# --- UT-SHP-006: over every kind of background -----------------------------------------------------------------------


def test_they_lie_over_a_library_picture_a_painting_and_a_drawing_alike():
    backgrounds = (
        load_background("teal-wash"),
        painting("Colours: green.", 1),
        draw_backdrop(DARK_ON_LIGHT, AdSize.STORY, 1),
    )
    places = []
    for background in backgrounds:
        scene = _scene("quiet_space", AdSize.STORY, background=background)
        changed = _changed(compose(scene).image, compose(_with(scene, Shape.LANTERNS)).image)
        places.append(changed.getbbox())

    assert places[0]
    for place in places[1:]:
        assert all(abs(one - other) <= 4 for one, other in zip(place, places[0], strict=True))


def test_a_picture_with_shapes_has_the_size_of_the_ad():
    png = render_design(_with(_scene("frame", AdSize.FB), *ALL)).png

    assert Image.open(io.BytesIO(png)).size == SIZES[AdSize.FB][:2]
