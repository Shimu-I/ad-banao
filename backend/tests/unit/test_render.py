"""The ad renderer: sizes, colours, the photo, text that is too long, and repeatable output."""

import io

import pytest

pytest.importorskip("PIL")

from PIL import Image

from app.rendering.render import render_ad
from app.rendering.scene import SIZES, TEMPLATES, AdScene


def scene(**kw) -> AdScene:
    base = dict(
        headline="Pure mustard oil", tagline="Cold pressed.", cta="Order now", price="৳285", brand_name="Shonar Gram"
    )
    return AdScene(**{**base, **kw})


def decode(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


def solid_png(color, size=(800, 800)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, format="PNG")
    return out.getvalue()


@pytest.mark.tc("UT-RND-007")
@pytest.mark.parametrize("size", list(SIZES))
def test_each_size_has_the_right_dimensions(size):
    img = decode(render_ad(scene(size=size)))
    assert img.size == SIZES[size][:2]


@pytest.mark.tc("UT-RND-008")
@pytest.mark.parametrize("name", list(TEMPLATES))
def test_template_background_color(name):
    img = decode(render_ad(scene(template=name, size="fb")))
    bg = TEMPLATES[name][0].lstrip("#")
    expected = tuple(int(bg[i : i + 2], 16) for i in (0, 2, 4))
    assert img.getpixel((SIZES["fb"][0] - 5, 5)) == expected  # top right corner is plain background


@pytest.mark.tc("UT-RND-009")
def test_the_photo_is_placed_in_its_box_and_not_changed():
    photo = solid_png((200, 10, 10))
    before = bytes(photo)
    img = decode(render_ad(scene(photo=photo, size="fb")))
    r, g, b = img.getpixel((100, 300))  # inside the photo box on the left
    assert r > 190
    assert g < 30
    assert b < 30
    assert photo == before


@pytest.mark.tc("UT-RND-010")
def test_no_photo_draws_a_placeholder():
    img = decode(render_ad(scene(size="ig")))
    assert img.getpixel((5, 5)) == (0xE9, 0xDF, 0xC4)


@pytest.mark.tc("UT-RND-010")
def test_a_broken_photo_does_not_stop_the_ad():
    img = decode(render_ad(scene(photo=b"not an image")))
    assert img.size == SIZES["fb"][:2]


@pytest.mark.tc("UT-RND-001")
def test_a_very_long_headline_stays_inside_the_picture():
    long = "word " * 80
    img = decode(render_ad(scene(headline=long, tagline=long, size="banner")))
    assert img.size == SIZES["banner"][:2]
    bg = TEMPLATES["forest"][0].lstrip("#")
    expected = tuple(int(bg[i : i + 2], 16) for i in (0, 2, 4))
    assert img.getpixel((SIZES["banner"][0] - 3, SIZES["banner"][1] - 3)) == expected  # nothing spilled into the corner


@pytest.mark.tc("UT-RND-011")
def test_same_input_gives_the_same_bytes():
    first = render_ad(scene(original_price="৳350", unit="500 g"))
    second = render_ad(scene(original_price="৳350", unit="500 g"))

    assert first == second


@pytest.mark.tc("UT-RND-013")
def test_unknown_size_or_template_is_refused():
    with pytest.raises(ValueError, match="unknown size"):
        scene(size="poster")
    with pytest.raises(ValueError, match="unknown template"):
        scene(template="neon")


def _busy_right_photo() -> bytes:
    """Plain grey, except a striped patch at the far right (the 'product')."""
    from PIL import ImageDraw

    img = Image.new("RGB", (1600, 800), (200, 200, 200))
    d = ImageDraw.Draw(img)
    for x in range(1250, 1600, 20):
        d.rectangle((x, 100, x + 9, 700), fill=(180, 20, 20))
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


@pytest.mark.tc("UT-RND-014")
def test_the_crop_keeps_the_busy_part_of_the_photo():
    from app.rendering.render import _cover

    crop = _cover(_busy_right_photo(), 528, 630)
    reds = sum(1 for px in crop.get_flattened_data() if px[0] > 150 and px[1] < 60)
    assert reds > 2000  # a plain middle crop would show none of the stripes


@pytest.mark.tc("UT-RND-014")
def test_a_photo_that_already_fits_is_not_shifted():
    from app.rendering.render import _focus_offset

    assert _focus_offset(Image.new("RGB", (100, 100)), 0, True) == 0


@pytest.mark.tc("UT-RND-015")
def test_a_background_image_shows_behind_the_ad_and_the_words_get_a_panel():
    bg = Image.new("RGB", (300, 200), (250, 200, 120))
    buf = io.BytesIO()
    bg.save(buf, "PNG")
    png = render_ad(scene(photo=solid_png((20, 40, 90)), background=buf.getvalue()))
    img = decode(png)
    assert img.size == SIZES["fb"][:2]
    assert img.getpixel((1180, 5)) != (250, 200, 120)  # the panel covers the text side
    plain = decode(render_ad(scene(photo=solid_png((20, 40, 90)))))
    assert img.getpixel((1180, 5)) != plain.getpixel((1180, 5)) or img.tobytes() != plain.tobytes()


@pytest.mark.tc("UT-RND-008")
def test_no_background_keeps_the_plain_template_colour():
    img = decode(render_ad(scene(photo=solid_png((20, 40, 90)))))
    assert img.getpixel((SIZES["fb"][0] - 5, 5)) == (0x1D, 0x4A, 0x37)


@pytest.mark.tc("UT-RND-002")
def test_a_layout_changes_the_picture_and_a_bad_one_changes_nothing():
    plain = render_ad(scene())
    custom = render_ad(
        scene(
            layout={
                "headline": {"x": 10, "y": 10, "w": 60, "fs": 6, "color": "#ff0000"},
                "price": {"hidden": True},
                "extras": [{"text": "Free delivery", "x": 10, "y": 80, "w": 40, "fs": 3}],
            }
        )
    )
    assert custom != plain
    assert decode(custom).size == SIZES["fb"][:2]
    junk = render_ad(scene(layout={"unknown": 1, "price": {"x": "left", "hidden": "yes"}, "extras": "nope"}))
    assert junk == plain


@pytest.mark.tc("REG-045")
def test_a_hidden_added_text_is_not_drawn():
    added = {"text": "Free delivery", "x": 10, "y": 80, "w": 40, "fs": 3}
    alone, shown = (render_ad(scene(layout={"extras": extras})) for extras in ([], [added]))
    assert render_ad(scene(layout={"extras": [{**added, "hidden": True}]})) == alone
    assert render_ad(scene(layout={"extras": [{**added, "hidden": True}, added]})) == shown
    assert render_ad(scene(layout={"extras": [{**added, "hidden": True}] * 6 + [added]})) == alone  # hidden ones count


@pytest.mark.tc("UT-RND-003")
def test_every_piece_can_be_hidden_without_breaking_the_picture():
    hidden = {k: {"hidden": True} for k in ("photo", "logo", "headline", "tagline", "price", "button")}
    for key in SIZES:
        assert decode(render_ad(scene(size=key, layout=hidden))).size == SIZES[key][:2]


@pytest.mark.tc("UT-RND-014")
def test_the_photo_can_fill_the_whole_ad():
    full = render_ad(scene(layout={"photo": {"x": 0, "y": 0, "w": 100, "h": 100}}))
    assert full != render_ad(scene())


@pytest.mark.tc("UT-RND-016")
def test_the_brand_logo_is_drawn_and_without_one_no_tag_is_drawn():
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGBA", (200, 100), (200, 0, 0, 255)).save(buf, "PNG")
    plain = render_ad(scene())
    with_logo = render_ad(scene(logo=buf.getvalue()))
    assert with_logo != plain
    assert render_ad(scene(logo=b"not an image")) == plain  # a bad logo never breaks the ad


@pytest.mark.tc("UT-RND-014")
def test_the_user_can_choose_which_part_of_the_photo_shows():
    from PIL import Image

    buf = io.BytesIO()
    tall = Image.new("RGB", (400, 1200), "white")
    tall.paste((200, 0, 0), (0, 0, 400, 100))  # a red band at the top
    tall.save(buf, "PNG")
    photo = buf.getvalue()
    top = render_ad(scene(photo=photo, layout={"photo": {"x": 0, "y": 0, "w": 100, "h": 100, "fx": 50, "fy": 0}}))
    bottom = render_ad(scene(photo=photo, layout={"photo": {"x": 0, "y": 0, "w": 100, "h": 100, "fx": 50, "fy": 100}}))
    zoomed = render_ad(scene(photo=photo, layout={"photo": {"x": 0, "y": 0, "w": 100, "h": 100, "fy": 0, "zoom": 2}}))
    assert len({top, bottom, zoomed}) == 3
    red_top = decode(top).getpixel((50, 10))
    assert red_top[0] > 150
    assert red_top[1] < 80


@pytest.mark.tc("UT-RND-014")
def test_a_very_large_jpeg_is_still_cut_to_the_box_size():
    """Big photos are decoded smaller first (fast, low memory); the cut-out must still be exactly the box."""
    from app.rendering.render import _cover

    buf = io.BytesIO()
    Image.new("RGB", (4000, 3000), (200, 80, 40)).save(buf, "JPEG", quality=85)
    out = _cover(buf.getvalue(), 800, 600)
    assert out.size == (800, 600)
    zoomed = _cover(buf.getvalue(), 800, 600, (50, 50, 2.0))
    assert zoomed.size == (800, 600)


@pytest.mark.tc("UT-RND-008")
def test_the_user_can_colour_the_badge_the_button_and_the_ad():
    s = scene()
    plain = render_ad(s)
    s.layout = {"bg_color": "#ff0000", "price": {"fill": "#0000ff", "color": "#ffff00"}, "button": {"fill": "#00ff00"}}
    out = Image.open(io.BytesIO(render_ad(s))).convert("RGB")
    assert out.getpixel((out.width - 3, out.height - 3)) == (255, 0, 0)  # the ad itself
    colours = {c for _, c in out.getcolors(10_000_000)}
    assert (0, 0, 255) in colours
    assert (0, 255, 0) in colours
    assert (255, 255, 0) in colours
    assert plain != render_ad(s)
    s.layout = {"bg_color": "not a colour", "price": {"fill": "red"}}
    back = Image.open(io.BytesIO(render_ad(s))).convert("RGB")
    assert back.getpixel((back.width - 3, back.height - 3)) != (255, 0, 0)
