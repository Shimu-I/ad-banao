"""The preview is the finished picture made smaller, never a second way of drawing (P4-06)."""

import io

import pytest
from PIL import Image

from app.rendering.render import PREVIEW_MAX_SIDE, render
from app.rendering.scene import SIZES, TEMPLATES, AdScene
from tests.support.goldens import GOLDENS, LIMIT, mean_difference
from tests.unit.test_golden_images import LOGO, PHOTO


def _scene(size, template="forest", **changes) -> AdScene:
    facts = {
        "headline": "Pure mustard oil",
        "tagline": "Cold pressed in Bogura, bottled the same week.",
        "cta": "Order now",
        "price": "৳1,299",
        "original_price": "৳1,499",
        "unit": "1 L",
        "brand_name": "Shonar Gram",
        "photo": PHOTO,
        "logo": LOGO,
    }
    return AdScene(size=size, template=template, **{**facts, **changes})


def _open(png: bytes) -> Image.Image:
    return Image.open(io.BytesIO(png)).convert("RGB")


@pytest.mark.tc("UT-RND-017")
@pytest.mark.parametrize("template", list(TEMPLATES))
@pytest.mark.parametrize("size", list(SIZES))
def test_a_preview_is_its_golden_picture_made_smaller(size, template):
    preview = _open(render(_scene(size, template), max_side=PREVIEW_MAX_SIDE).png)
    golden = Image.open(GOLDENS / f"{size}-{template}.png").convert("RGB")

    assert mean_difference(golden.resize(preview.size, Image.Resampling.LANCZOS), preview) < LIMIT


@pytest.mark.tc("UT-RND-017")
@pytest.mark.parametrize("size", list(SIZES))
def test_shortened_words_and_moved_pieces_are_the_same_in_the_preview(size):
    """Words wrap and shrink by whole pixels, so drawing on a smaller canvas would break the lines elsewhere."""
    scene = _scene(
        size,
        headline="Pure mustard oil from the old mill in Bogura " * 4,
        layout={
            "price": {"x": 60, "y": 10, "fs": 6},
            "extras": [{"id": "a", "text": "Free delivery in Dhaka", "x": 5, "y": 5}],
        },
    )

    preview, final = _open(render(scene, max_side=PREVIEW_MAX_SIDE).png), _open(render(scene).png)

    assert mean_difference(final.resize(preview.size, Image.Resampling.LANCZOS), preview) < LIMIT


@pytest.mark.tc("UT-RND-017")
@pytest.mark.parametrize(
    ("size", "expected"), [("fb", (600, 315)), ("ig", (600, 600)), ("story", (338, 600)), ("banner", (600, 150))]
)
def test_no_side_of_a_preview_is_longer_than_the_limit(size, expected):
    assert _open(render(_scene(size), max_side=PREVIEW_MAX_SIDE).png).size == expected


@pytest.mark.tc("UT-RND-017")
def test_a_limit_above_the_real_size_does_not_enlarge_the_picture():
    assert _open(render(_scene("banner"), max_side=5000).png).size == (1200, 300)
