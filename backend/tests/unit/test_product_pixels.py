"""The product in a finished picture is compared with the seller's photo (P6-08).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (UT-INT-001 to 004).
"""

import hashlib
import io
from dataclasses import replace
from itertools import cycle

import pytest
from PIL import Image, ImageDraw, ImageEnhance

from app.domain.catalog import AdSize
from app.domain.check_rules import RULES
from app.domain.product_look import ProductLook
from app.domain.readability import Area, MeasuredAd
from app.rendering.compositor import measured_design
from app.rendering.cutout import make_cutout
from app.rendering.product_pixels import TOLERANCE, compare, look_at
from app.rendering.render import measured_page
from app.rendering.scene import SIZES, AdScene
from app.verification.rules import run_rules
from tests.unit.test_designed_ads import ARCHETYPES, BANGLA, _scene
from tests.unit.test_rule_engine import _context

LAYOUTS = {
    "standard": None,
    "moved over the edge": {"photo": {"x": 61, "y": 33, "w": 55, "h": 60}},
    "zoomed": {"photo": {"fx": 80, "fy": 10, "zoom": 3.3, "x": 3.3, "y": 7.7, "w": 51.1, "h": 44.7}},
}


def _bytes(picture, kind="PNG", **options):
    out = io.BytesIO()
    picture.save(out, kind, **options)
    return out.getvalue()


def _busy(size, grain, kind="PNG", **options):
    """A photo full of small coloured squares: the hardest to scale the same way twice."""
    small = size[0] // grain, size[1] // grain
    dots = Image.frombytes("RGB", small, hashlib.shake_256(b"dots").digest(small[0] * small[1] * 3))
    return _bytes(dots.resize(size, Image.Resampling.NEAREST), kind, **options)


def _turned():
    exif = Image.Exif()
    exif[274] = 6  # shown a quarter turn to the right
    return _busy((3000, 2000), 16, "JPEG", exif=exif)


PHOTOS = {"small": _busy((330, 400), 6), "sharp": _busy((1500, 1100), 1), "turned and big": _turned()}


def _cut(photo):
    with Image.open(io.BytesIO(photo)) as stored:
        wide, high = stored.size if stored.getexif().get(274) != 6 else stored.size[::-1]
    outline = Image.new("RGBA", (wide // 3, high // 3))
    ImageDraw.Draw(outline).ellipse((wide // 12, high // 15, wide // 4, high * 2 // 7), fill=(0, 0, 255, 255))
    return make_cutout(photo, _bytes(outline))


def _plain(size=AdSize.FB, photo=PHOTOS["small"], **changes):
    given = {"headline": "Oil", "tagline": "Pure", "cta": "Order now", "price": "৳285", "brand_name": "Shonar"}
    return measured_page(AdScene(**{**given, **changes}, size=size, photo=photo))


def _look(page, picture=None):
    scene = page.scene
    return compare(picture or page.finished(), scene.photo, page.placement(), scene.cutout)


def _found(look):
    picture = MeasuredAd(AdSize.FB, (), None, Area(0, 0, 100, 100), look)
    return [one for one in run_rules(replace(_context(), picture=picture), RULES) if one.rule == "product_pixels"]


# --- UT-INT-001: what the renderer draws is the photo -----------------------------------------------------------------


@pytest.mark.parametrize("is_cut", [False, True], ids=["photo", "cutout"])
@pytest.mark.parametrize("photo", PHOTOS.values(), ids=PHOTOS)
@pytest.mark.parametrize("size", list(AdSize))
def test_every_ad_as_it_is_drawn_shows_the_photo(size, photo, is_cut):
    cutout = _cut(photo) if is_cut else None
    pages = [_plain(size, photo, cutout=cutout, layout=layout) for layout in LAYOUTS.values()]
    pages += [
        measured_design(_scene(one, size, photo=photo, cutout=cutout, layout=layout, **BANGLA))
        for one, layout in zip(list(ARCHETYPES)[len(size) % 2 :: 2], cycle(LAYOUTS.values()), strict=False)
    ]

    for page in pages:
        look = _look(page)
        assert look.squares > 0
        assert (look.different, look.largest <= TOLERANCE) == (0, True), page.placement()


@pytest.mark.parametrize("size", list(AdSize))
def test_enough_of_the_product_is_free_in_every_arrangement(size):
    photo = PHOTOS["small"]
    for one in ARCHETYPES:
        for cutout in (None, _cut(photo)):
            [found] = _found(_look(measured_design(_scene(one, size, photo=photo, cutout=cutout, **BANGLA))))
            assert found.result == "verified", (one, cutout is not None, found.evidence)


# --- UT-INT-002: a changed product is found -------------------------------------------------------------------------


def _painted_over(picture, box):
    ImageDraw.Draw(picture).ellipse(box, fill="#2255cc")
    return picture


def _product(page):
    left, top, right, bottom = page.placement().place
    return (left + right) / 2, (top + bottom) / 2


@pytest.mark.parametrize("is_cut", [False, True], ids=["photo", "cutout"])
def test_a_small_change_on_the_product_is_found(is_cut):
    page = _plain(cutout=_cut(PHOTOS["small"]) if is_cut else None)
    x, y = _product(page)

    look = _look(page, _painted_over(page.finished(), (x - 12, y - 12, x + 12, y + 12)))

    assert look.different > 0
    assert look.largest > TOLERANCE


@pytest.mark.parametrize(
    "change",
    [
        lambda picture: ImageEnhance.Brightness(picture).enhance(0.75),
        lambda picture: ImageEnhance.Color(picture).enhance(0.2),
        lambda picture: picture.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
        lambda picture: Image.new("RGB", picture.size, "white"),
    ],
    ids=["darker", "pale", "mirrored", "empty"],
)
def test_a_product_that_looks_different_is_found(change):
    page = _plain(AdSize.IG)
    assert _look(page, change(page.finished())).different > 0


def test_a_cutout_of_another_product_is_found_by_the_original_photo():
    page = _plain(cutout=_cut(_busy((330, 400), 40)))
    assert _look(page).different > 0


# --- UT-INT-003: words on the product are no change of it -------------------------------------------------------------


def test_words_on_the_product_are_left_out_and_counted():
    free = _look(_plain())
    layout = {
        "extras": [{"text": "Free delivery today", "x": 5, "y": 40, "w": 38, "fs": 4}],
        "price": {"x": 5, "y": 70},
    }
    covered = _look(_plain(layout=layout))

    assert (covered.squares, covered.different) == (free.squares, 0)
    assert covered.compared < free.compared


def test_a_hidden_or_unreadable_photo_has_nothing_to_compare():
    assert _plain(layout={"photo": {"hidden": True}}).placement() is None
    assert _plain(photo=b"broken").placement() is None


@pytest.mark.parametrize("picture", [b"broken", _bytes(Image.new("RGB", (600, 315)))], ids=["damaged", "wrong size"])
def test_a_picture_that_cannot_be_the_ad_is_told(picture):
    page = _plain()
    found = look_at(picture, SIZES[AdSize.FB][:2], page.scene.photo, page.placement())
    assert found == ProductLook(has_picture=False)


# --- UT-INT-004: what the rule says -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("look", "result", "code"),
    [
        (ProductLook(squares=100, compared=80), "verified", "product_ok"),
        (ProductLook(squares=100, compared=80, different=1, largest=40), "issue_found", "product_changed"),
        (ProductLook(has_picture=False), "issue_found", "picture_missing"),
        (ProductLook(squares=100), "cannot_verify", "product_hidden"),
        (ProductLook(squares=100, compared=4), "cannot_verify", "product_hidden"),
        (
            ProductLook(squares=100, compared=80, different=9, largest=40, is_outdated=True),
            "cannot_verify",
            "picture_old",
        ),
        (ProductLook(squares=100, compared=80, is_outdated=True), "verified", "product_ok"),
    ],
)
def test_the_rule_decides_by_the_squares(look, result, code):
    [found] = _found(look)

    assert (found.result, found.code, found.blocking, found.module) == (result, code, True, "integrity")
    assert bool(found.suggestion) == (result != "verified")


def test_without_a_look_there_is_no_result():
    assert _found(None) == []
