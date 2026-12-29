"""Golden images (UT-RND-004; P1-19): every size x template of one fixed scene matches its approved picture.

A picture that differs (mean absolute difference over all channels of 1.5 or more, out of 255) or has no golden yet
fails, and its candidate and a diff picture are written to reports/goldens/. Goldens change only through the approval
step: `make goldens-review` (side-by-side page), then `make goldens-approve REASON="..."`, which copies the candidates
into backend/tests/goldens/render/ and records who approved what in backend/tests/goldens/APPROVALS.md.
"""

from __future__ import annotations

import io

import pytest
from PIL import Image, ImageDraw

from app.rendering.render import render_ad
from app.rendering.scene import SIZES, TEMPLATES, AdScene
from tests.support.goldens import assert_matches_golden, mean_difference


def _photo() -> bytes:
    """A fixed product photo: a gradient with a few shapes, so crops and scaling show up in a diff."""
    picture = Image.merge(
        "RGB",
        [
            Image.linear_gradient("L").resize((800, 600)),
            Image.linear_gradient("L").rotate(90).resize((800, 600)),
            Image.new("L", (800, 600), 90),
        ],
    )
    draw = ImageDraw.Draw(picture)
    draw.ellipse((250, 150, 550, 450), fill=(240, 200, 40))
    draw.rectangle((60, 420, 300, 560), fill=(30, 60, 140))
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def _logo() -> bytes:
    picture = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(picture).ellipse((10, 10, 190, 190), fill=(200, 40, 60, 255))
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


PHOTO, LOGO = _photo(), _logo()


@pytest.mark.tc("UT-RND-004")
@pytest.mark.parametrize("template", list(TEMPLATES))
@pytest.mark.parametrize("size", list(SIZES))
def test_render_matches_its_golden(size, template):
    name = f"{size}-{template}"
    scene = AdScene(
        headline="Pure mustard oil",
        tagline="Cold pressed in Bogura, bottled the same week.",
        cta="Order now",
        price="৳1,299",
        original_price="৳1,499",
        unit="1 L",
        brand_name="Shonar Gram",
        size=size,
        template=template,
        photo=PHOTO,
        logo=LOGO,
    )

    assert_matches_golden(name, Image.open(io.BytesIO(render_ad(scene))))


@pytest.mark.tc("UT-RND-004")
def test_the_difference_measure():
    black, white = Image.new("RGB", (4, 4), (0, 0, 0)), Image.new("RGB", (4, 4), (255, 255, 255))
    grey = Image.new("RGB", (4, 4), (0, 0, 3))

    assert mean_difference(black, black) == 0
    assert mean_difference(black, white) == 255
    assert mean_difference(black, grey) == pytest.approx(1.0)  # one channel off by 3 -> 3 / 3 channels
