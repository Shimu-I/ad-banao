"""The render spec says what the renderer really does, so no client keeps its own copy (P4-06)."""

import io

import pytest
from PIL import Image

from app.core.errors import NotFoundError
from app.rendering.backgrounds import BACKGROUNDS
from app.rendering.layout import apply_layout
from app.rendering.render import PREVIEW_MAX_SIDE
from app.rendering.scene import FONT_PCT, LAYOUTS, RENDERER_VERSION, SIZES, TEMPLATES
from app.services import render_spec as service

BIG = 1000


@pytest.mark.tc("UT-RND-018")
def test_sizes_and_colour_sets_are_the_renderers_own():
    spec = service.render_spec()

    assert {one.key: (one.width, one.height, one.label) for one in spec.sizes} == SIZES
    assert {one.key: (one.background, one.text, one.accent) for one in spec.templates} == TEMPLATES
    assert spec.renderer_version == RENDERER_VERSION


@pytest.mark.tc("UT-RND-018")
@pytest.mark.parametrize("size", list(SIZES))
def test_every_slot_is_where_the_renderer_puts_the_piece(size):
    [archetype] = service.render_spec().archetypes

    slots = {name: slot.model_dump(exclude_none=True) for name, slot in archetype.layouts[size]}

    for name, box in LAYOUTS[size].items():
        expected = dict(zip(("x", "y", "w", "h"), box, strict=False))
        if name != "photo":
            expected["fs"] = FONT_PCT[size][name]
        assert slots.pop(name) == expected
    assert slots == {}


@pytest.mark.tc("UT-RND-018")
def test_the_limits_are_where_the_renderer_stops():
    limits = service.render_spec().limits
    base = {"photo": (0, 0, 44, 100), "headline": (50, 22, 46)}
    asked = {
        "photo": {"zoom": BIG},
        "headline": {"x": BIG, "w": 0, "fs": BIG},
        "extras": [{"text": "x" * BIG, "fs": 0}] * BIG,
    }

    boxes, fonts, changes = apply_layout(base, {}, asked)

    assert (boxes["headline"][0], boxes["headline"][2]) == (limits.max_position, limits.min_text_width)
    assert fonts["headline"] == limits.max_font_size
    assert changes.photo_focus[2] == limits.max_zoom
    assert len(changes.extras) == limits.max_extras
    assert len(changes.extras[0]["text"]) == limits.max_extra_text
    assert changes.extras[0]["fs"] == limits.min_font_size
    assert limits.preview_max_side == PREVIEW_MAX_SIDE


@pytest.mark.tc("UT-RND-018")
def test_the_fonts_say_which_languages_they_can_draw():
    fonts = service.render_spec().fonts

    assert [(font.family, font.languages) for font in fonts] == [
        ("DM Sans", ["en"]),
        ("Noto Sans Bengali", ["bn"]),
        ("Hind Siliguri", ["bn"]),
    ]


@pytest.mark.tc("UT-RND-018")
def test_the_version_follows_the_content(monkeypatch):
    before = service.render_spec().version
    assert service.build_spec().version == before

    monkeypatch.setitem(TEMPLATES, "forest", ("#000000", "#ffffff", "#ff0000"))

    assert service.build_spec().version != before


@pytest.mark.tc("UT-RND-018")
@pytest.mark.parametrize("key", list(BACKGROUNDS))
def test_every_background_has_a_small_picture(key):
    [listed] = [one for one in service.render_spec().backgrounds if one.key == key]
    picture = service.background_thumbnail(key)

    assert listed.label == BACKGROUNDS[key]
    assert listed.image_url == f"/api/v1/render/background?key={key}"
    assert picture.media_type == "image/jpeg"
    assert max(Image.open(io.BytesIO(picture.data)).size) <= 400


@pytest.mark.tc("UT-RND-018")
@pytest.mark.parametrize("key", ["space", "../fonts/DMSans-Variable", ""])
def test_a_background_that_is_not_listed_is_not_found(key):
    with pytest.raises(NotFoundError):
        service.background_thumbnail(key)
