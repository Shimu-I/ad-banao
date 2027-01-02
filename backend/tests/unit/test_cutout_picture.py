"""Cutting a product out of its own photo along an outline (P5-16).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (UT-CUT-001 to 003).
"""

import io

import pytest
from PIL import Image, ImageDraw

from app.rendering.cutout import MAX_SIDE, CutoutError, is_cutout_of, make_cutout
from app.rendering.render import render
from app.rendering.scene import AdScene

RED, WALL = (200, 30, 30), (120, 160, 90)


def png(picture, kind="PNG", **options):
    out = io.BytesIO()
    picture.save(out, kind, **options)
    return out.getvalue()


def photo(size=(800, 600), kind="PNG", **options):
    """A red box in the middle, in front of a green wall."""
    picture = Image.new("RGB", size, WALL)
    width, height = size
    ImageDraw.Draw(picture).rectangle((width // 4, height // 4, width * 3 // 4, height * 3 // 4), fill=RED)
    return png(picture, kind, **options)


def outline(size=(400, 300), colour=(0, 0, 255), box=(0.25, 0.25, 0.75, 0.75)):
    """What a browser sends: its own colours are wrong on purpose."""
    picture = Image.new("RGBA", size, (*colour, 0))
    width, height = size
    place = (box[0] * width, box[1] * height, box[2] * width, box[3] * height)
    ImageDraw.Draw(picture).rectangle(place, fill=(*colour, 255))
    return png(picture)


def opened(data):
    with Image.open(io.BytesIO(data)) as picture:
        picture.load()
        return picture


def test_only_the_outline_is_taken_and_every_colour_comes_from_the_photo():
    cut = opened(make_cutout(photo(), outline()))

    assert (cut.mode, cut.size, cut.format) == ("RGBA", (800, 600), "PNG")
    assert cut.getpixel((400, 300)) == (*RED, 255)
    assert cut.getpixel((5, 5)) == (0, 0, 0, 0)  # nothing of the wall stays, not even under clear pixels
    seen = {pixel[:3] for _, pixel in cut.getcolors(1 << 20) if pixel[3]}
    assert (0, 0, 255) not in seen
    assert seen <= {RED, WALL}


def test_a_big_photo_is_made_smaller_and_a_turned_one_stands_upright():
    big = opened(make_cutout(photo((4000, 3000), "JPEG"), outline()))
    assert big.size == (MAX_SIDE, MAX_SIDE * 3 // 4)

    turned = Image.Exif()
    turned[274] = 6  # shown a quarter turn to the right
    upright = opened(make_cutout(photo((800, 600), "JPEG", exif=turned), outline((300, 400))))
    assert upright.size == (600, 800)


def test_parts_that_were_clear_in_the_photo_stay_clear():
    clear = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    ImageDraw.Draw(clear).rectangle((100, 75, 200, 225), fill=(*RED, 255))  # the left half of the outline

    cut = opened(make_cutout(png(clear), outline()))

    assert cut.getpixel((150, 150)) == (*RED, 255)
    assert cut.getpixel((250, 150))[3] == 0


@pytest.mark.parametrize(
    ("made", "code"),
    [
        (outline((300, 300)), "wrong_shape"),
        (png(Image.new("RGB", (400, 300))), "no_outline"),
        (outline(box=(0, 0, 1, 1)), "nothing_removed"),
        (outline(box=(0.5, 0.5, 0.52, 0.52)), "no_product"),
    ],
)
def test_an_outline_that_cannot_be_right_is_refused(made, code):
    with pytest.raises(CutoutError) as refused:
        make_cutout(photo(), made)
    assert refused.value.code == code


def test_a_cutout_is_recognised_and_a_changed_one_is_not():
    cut = make_cutout(photo(), outline())
    changed = opened(cut)
    changed.putpixel((400, 300), (201, 30, 30, 255))

    assert is_cutout_of(cut, photo())
    assert not is_cutout_of(png(changed), photo())
    assert not is_cutout_of(cut, png(Image.new("RGB", (800, 600), WALL)))
    assert not is_cutout_of(b"broken", photo())
    assert not is_cutout_of(cut, b"broken")


@pytest.mark.parametrize("size", ["fb", "ig", "story", "banner"])
def test_a_plain_ad_shows_the_cutout_whole_on_its_own_colour(size):
    words = {"headline": "Oil", "tagline": "Pure", "cta": "Order", "price": "৳285", "brand_name": "Shonar"}
    with_wall = opened(render(AdScene(**words, size=size, photo=photo())).png).convert("RGB")
    cut = make_cutout(photo(), outline())
    scene = AdScene(**words, size=size, photo=photo(), cutout=cut)
    without = opened(render(scene).png).convert("RGB")

    def count(picture, colour):
        near = [n for n, c in picture.getcolors(1 << 24) if max(abs(a - b) for a, b in zip(c, colour, strict=True)) < 6]
        return sum(near)

    assert count(with_wall, WALL) > 1000
    assert count(without, WALL) < 50
    assert count(without, RED) > 1000
    assert scene.photo == photo()


def test_a_damaged_cutout_is_reported_like_a_damaged_photo():
    result = render(AdScene("Oil", "", "Order", "৳285", "Shonar", photo=photo(), cutout=b"broken"))
    assert [warning.code for warning in result.warnings] == ["photo_unreadable"]
