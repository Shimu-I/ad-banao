"""The ad renderer: sizes, colours, the photo, text that is too long, and repeatable output."""

import io

import pytest

pytest.importorskip("PIL")

from PIL import Image  # noqa: E402

from app.rendering.render import render_ad  # noqa: E402
from app.rendering.scene import SIZES, TEMPLATES, AdScene  # noqa: E402


def scene(**kw) -> AdScene:
    base = dict(headline="Pure mustard oil", tagline="Cold pressed.", cta="Order now", price="৳285", brand_name="Shonar Gram")
    return AdScene(**{**base, **kw})


def decode(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


def solid_png(color, size=(800, 800)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, format="PNG")
    return out.getvalue()


@pytest.mark.parametrize("size", list(SIZES))
def test_each_size_has_the_right_dimensions(size):
    img = decode(render_ad(scene(size=size)))
    assert img.size == SIZES[size][:2]


@pytest.mark.parametrize("name", list(TEMPLATES))
def test_template_background_color(name):
    img = decode(render_ad(scene(template=name, size="fb")))
    bg = TEMPLATES[name][0].lstrip("#")
    expected = tuple(int(bg[i : i + 2], 16) for i in (0, 2, 4))
    assert img.getpixel((SIZES["fb"][0] - 5, 5)) == expected  # top right corner is plain background


def test_the_photo_is_placed_in_its_box_and_not_changed():
    photo = solid_png((200, 10, 10))
    before = bytes(photo)
    img = decode(render_ad(scene(photo=photo, size="fb")))
    r, g, b = img.getpixel((100, 300))  # inside the photo box on the left
    assert r > 190 and g < 30 and b < 30
    assert photo == before


def test_no_photo_draws_a_placeholder():
    img = decode(render_ad(scene(size="ig")))
    assert img.getpixel((5, 5)) == (0xE9, 0xDF, 0xC4)


def test_a_broken_photo_does_not_stop_the_ad():
    img = decode(render_ad(scene(photo=b"not an image")))
    assert img.size == SIZES["fb"][:2]


def test_a_very_long_headline_stays_inside_the_picture():
    long = "word " * 80
    img = decode(render_ad(scene(headline=long, tagline=long, size="banner")))
    assert img.size == SIZES["banner"][:2]
    bg = TEMPLATES["forest"][0].lstrip("#")
    expected = tuple(int(bg[i : i + 2], 16) for i in (0, 2, 4))
    assert img.getpixel((SIZES["banner"][0] - 3, SIZES["banner"][1] - 3)) == expected  # nothing spilled into the corner


def test_same_input_gives_the_same_bytes():
    assert render_ad(scene(original_price="৳350", unit="500 g")) == render_ad(scene(original_price="৳350", unit="500 g"))


def test_the_taka_sign_is_written_as_text_the_font_can_draw():
    from app.rendering.render import _safe

    assert _safe("৳285") == "Tk 285"


def test_unknown_size_or_template_is_refused():
    with pytest.raises(ValueError):
        scene(size="poster")
    with pytest.raises(ValueError):
        scene(template="neon")
