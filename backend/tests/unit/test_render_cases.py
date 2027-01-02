"""The renderer: the UT-RND cases from docs/testing/unit.md (UT-RND-004 goldens live in test_approve_goldens.py)."""

import io

import pytest
from PIL import Image, ImageChops

from app.rendering.layout import MAX_EXTRAS, apply_layout
from app.rendering.render import MIN_SHRINK, _fit, render_ad
from app.rendering.scene import TEMPLATES, AdScene

LEADING = 1.1


@pytest.mark.tc("UT-RND-001")
def test_a_long_headline_fits_its_box_or_is_shortened_at_the_size_floor():
    size, width, height = 60, 300.0, 140.0

    font, lines, line_height = _fit("Cold pressed mustard oil " * 12, size, 700, width, height, LEADING)

    fits = len(lines) * line_height <= height
    at_floor = font.size <= round(size * MIN_SHRINK) + 1 and lines[-1].endswith("...")
    assert fits or at_floor
    assert all(font.getlength(line) <= width for line in lines)


@pytest.mark.tc("UT-RND-002")
def test_the_layout_is_clamped_and_bad_values_ignored():
    base_layout = {"headline": [50.0, 20.0, 46.0], "tagline": [50, 40, 46], "price": [50, 60], "button": [50, 80]}
    extras = [{"text": f"extra {n}", "x": 10, "y": 10, "w": 40, "fs": 2} for n in range(10)]

    layout, font_sizes, overrides = apply_layout(
        {**base_layout, "logo": [5, 5, 10]},
        {"headline": 4.2},
        {"headline": {"x": 200, "fs": 50, "color": "red"}, "extras": extras},
    )

    assert layout["headline"][0] == 95
    assert font_sizes["headline"] == 12
    assert "headline" not in overrides.colors
    assert len(overrides.extras) == MAX_EXTRAS == 6


@pytest.mark.tc("UT-RND-003")
def test_a_hidden_price_is_not_drawn():
    def picture(layout: dict[str, object] | None) -> Image.Image:
        scene = AdScene(headline="Mustard oil", tagline="", cta="Order", price="৳285", brand_name="", layout=layout)
        return Image.open(io.BytesIO(render_ad(scene))).convert("RGB")

    shown, hidden = picture(None), picture({"price": {"hidden": True}})
    price_box = ImageChops.difference(shown, hidden).getbbox()
    background = tuple(int(TEMPLATES["forest"][0].lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))

    assert price_box is not None
    assert {colour for _, colour in hidden.crop(price_box).getcolors(1 << 24)} == {background}


@pytest.mark.tc("REG-043")
@pytest.mark.parametrize("word", ["www.shonargram-mustard-oil.example.com", "স্বাস্থ্যকররান্নাঘরেরসরিষারতেল"])
def test_a_word_wider_than_its_box_gets_smaller_and_is_then_broken(word):
    width = 200.0

    font, lines, _ = _fit(f"{word} now", 60, 700, width, 400.0, LEADING)

    assert all(font.getlength(line) <= width for line in lines)
    assert "".join(lines).replace(" ", "") == f"{word}now"  # nothing is lost
    roomy, whole, _ = _fit(word, 60, 700, 900.0, 400.0, LEADING)
    assert whole == [word]
    assert roomy.size > font.size
