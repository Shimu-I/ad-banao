"""Draws a background from the colours of an ad: a gradient, a few large soft shapes and a fine grain.

It is the last way to get a background, so it needs no service and cannot fail. The colours stay between those the
palette engine promises to be readable, and the accent is mixed in only as far as the words allow.
"""

import hashlib
import io
from collections.abc import Callable, Iterator

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter

from app.domain.palette import Palette, contrast
from app.rendering.scene import SIZES

READABLE = 4.5
_TINTS = (0.22, 0.16, 0.1, 0.05)  # how much accent a shape has; the first that keeps the words readable
_GRAIN = 3  # of 255, to each side: enough against stripes in the gradient, too little to see
_GRAIN_TILE = 256
_EVEN = 128  # what grain adds nothing at
_QUALITY = 88

Colour = tuple[int, int, int]
_Shapes = Callable[[ImageDraw.ImageDraw, Iterator[float], int, int], None]


def draw_backdrop(palette: Palette, size: str, seed: int) -> bytes:
    """A JPEG in the size of the ad. The same palette, size and seed give the same picture.

    Args:
        palette: The colours of the ad.
        size: One of app.rendering.scene.SIZES.
        seed: Chooses the shapes and their places.
    """
    width, height = SIZES[size][:2]
    chance = _chance(seed)
    picture = Image.composite(
        Image.new("RGB", (width, height), palette.surface),
        Image.new("RGB", (width, height), palette.background),
        _slope(width, height, turned=next(chance) < 1 / 2),
    )
    mask = Image.new("L", (width, height))
    _SHAPES[seed % len(_SHAPES)](ImageDraw.Draw(mask), chance, width, height)
    picture.paste(_shape_colour(palette), mask=mask.filter(ImageFilter.GaussianBlur(min(width, height) / 60)))
    out = io.BytesIO()
    _with_grain(picture, seed).save(out, "JPEG", quality=_QUALITY)
    return out.getvalue()


def _chance(seed: int) -> Iterator[float]:
    """Numbers from 0 to 1 that look random and are the same for the same seed."""
    for byte in hashlib.shake_256(f"shapes {seed}".encode()).digest(64):
        yield byte / 255


def _slope(width: int, height: int, *, turned: bool) -> Image.Image:
    """A mask that gets lighter from the top down, or from the bottom up."""
    slope = Image.linear_gradient("L")
    if turned:
        slope = slope.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    return slope.resize((width, height), Image.Resampling.BICUBIC)


def _shape_colour(palette: Palette) -> Colour:
    """The background with as much accent as the words allow; the plain surface when they allow none."""
    ground, accent = _rgb(palette.background), _rgb(palette.accent)
    for part in _TINTS:
        mixed = _mixed(ground, accent, part)
        if contrast(palette.text, "#{:02x}{:02x}{:02x}".format(*mixed)) >= READABLE:
            return mixed
    return _rgb(palette.surface)


def _rgb(colour: str) -> Colour:
    red, green, blue = ImageColor.getrgb(colour)[:3]
    return red, green, blue


def _mixed(one: Colour, other: Colour, part: float) -> Colour:
    red, green, blue = (round(a + (b - a) * part) for a, b in zip(one, other, strict=True))
    return red, green, blue


def _circles(draw: ImageDraw.ImageDraw, chance: Iterator[float], width: int, height: int) -> None:
    """Three large circles that lie partly outside."""
    longer = max(width, height)
    for corner in ((0, 0), (1, 1), (1, 0)):
        radius = longer * (0.12 + 0.16 * next(chance))
        x, y = (corner[0] + (next(chance) - 0.5) / 4) * width, (corner[1] + (next(chance) - 0.5) / 4) * height
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=round(150 + 105 * next(chance)))


def _hills(draw: ImageDraw.ImageDraw, chance: Iterator[float], width: int, height: int) -> None:
    """Two wide arcs along the lower edge, like a horizon."""
    for strength in (130, 255):
        middle, top = width * next(chance), height * (0.72 + 0.16 * next(chance))
        draw.ellipse((middle - width, top, middle + width, top + 2 * height), fill=strength)


def _bands(draw: ImageDraw.ImageDraw, chance: Iterator[float], width: int, height: int) -> None:
    """Two slanting bands."""
    lean = height * (0.3 + 0.4 * next(chance))
    for part in (0.05 + 0.2 * next(chance), 0.65 + 0.2 * next(chance)):
        left, thick = part * width, width * (0.08 + 0.1 * next(chance))
        corners = [(left + lean, 0), (left + lean + thick, 0), (left + thick, height), (left, height)]
        draw.polygon(corners, fill=round(140 + 115 * next(chance)))


_SHAPES: tuple[_Shapes, ...] = (_circles, _hills, _bands)


def _with_grain(picture: Image.Image, seed: int) -> Image.Image:
    """The picture with a little noise that is as often lighter as darker."""
    noise = hashlib.shake_256(f"grain {seed}".encode()).digest(_GRAIN_TILE**2)
    tile = Image.frombytes("L", (_GRAIN_TILE, _GRAIN_TILE), noise)
    tile = tile.point([_EVEN + round((level / 255 * 2 - 1) * _GRAIN) for level in range(256)])
    grain = Image.new("L", picture.size)
    for left in range(0, picture.width, _GRAIN_TILE):
        for top in range(0, picture.height, _GRAIN_TILE):
            grain.paste(tile, (left, top))
    return ImageChops.add(picture, Image.merge("RGB", (grain, grain, grain)), offset=-_EVEN)
