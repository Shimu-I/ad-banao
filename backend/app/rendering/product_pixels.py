"""Compares the product in a finished picture with the seller's own photo (P6-08, ADR 0062).

The renderer says which part of the photo it showed and where. From that the same part is made again straight from the
stored photo, by other steps than the renderer's, and both are compared in small squares. Words, buttons and the logo
may cover the product, so the squares under them are left out.
"""

import io
import math
from collections.abc import Iterable
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from app.domain.product_look import ProductLook

Box = tuple[float, float, float, float]
"""Left, top, right and bottom."""

TOLERANCE = 24
"""Of 255, for the mean colour of a square: more than scaling in two steps changes, less than an eye sees at once."""
_SQUARES = (8, 4, 2)  # pixels: the first size that fits into what is seen of the product
_EDGE = 5  # pixels: this window leaves out the soft edge of a cutout
_OPAQUE = 255


@dataclass(frozen=True)
class Placement:
    """Which part of the photo is shown where.

    Attributes:
        part: The shown part of the upright photo, each side as a share of the photo from 0 to 1.
        place: Where that part is in the finished picture, in pixels.
        covers: The places that something was drawn on after the product, in pixels.
        stands_free: Whether the photo's surroundings were cut off.
    """

    part: Box
    place: Box
    covers: tuple[Box, ...] = ()
    stands_free: bool = False


def compare(picture: Image.Image, photo: bytes, placement: Placement, outline: bytes | None = None) -> ProductLook:
    """Look whether the picture shows the photo.

    Args:
        picture: The finished ad.
        photo: The seller's original photo. Every colour is compared with this one.
        placement: Where the renderer put it.
        outline: The cutout of that photo when the ad shows one; only its outline is used.
    """
    left, top = (max(math.ceil(one), 0) for one in placement.place[:2])
    right = min(math.floor(placement.place[2]), picture.width)
    bottom = min(math.floor(placement.place[3]), picture.height)
    if left >= right or top >= bottom:
        return ProductLook()
    area = (left, top, right, bottom)
    source = _source(placement, area)
    expected = _shown_part(photo, source, (right - left, bottom - top))
    seen = Image.new("L", expected.size, _OPAQUE)
    if placement.stands_free:
        alpha = _shown_part(outline or photo, source, expected.size, mode="RGBA").getchannel("A")
        seen = alpha.point(lambda level: _OPAQUE if level == _OPAQUE else 0).filter(ImageFilter.MinFilter(_EDGE))
    free = seen.copy()
    pen = ImageDraw.Draw(free)
    for cover in placement.covers:
        pen.rectangle(_inside(cover, left, top), fill=0)
    actual = picture.crop(area).convert("RGB")
    for side in _SQUARES:
        look = _by_squares(actual, expected, seen, free, side)
        if look.compared:
            break
    return look


def look_at(
    png: bytes, size: tuple[int, int], photo: bytes, placement: Placement, outline: bytes | None = None
) -> ProductLook:
    """compare() for a stored picture, which can be damaged or have another size than the ad."""
    try:
        with Image.open(io.BytesIO(png)) as stored:
            if stored.size != size:
                return ProductLook(has_picture=False)
            picture = stored.convert("RGB")
    except (OSError, ValueError, SyntaxError):  # what Pillow raises for damaged files
        return ProductLook(has_picture=False)
    return compare(picture, photo, placement, outline)


def _source(placement: Placement, area: tuple[int, int, int, int]) -> Box:
    """The part of the photo that fills these whole pixels."""
    (x0, y0, x1, y1), (left, top, right, bottom) = placement.part, placement.place
    across, down = (x1 - x0) / (right - left), (y1 - y0) / (bottom - top)
    return (
        x0 + (area[0] - left) * across,
        y0 + (area[1] - top) * down,
        x0 + (area[2] - left) * across,
        y0 + (area[3] - top) * down,
    )


def _shown_part(data: bytes, part: Box, size: tuple[int, int], mode: str = "RGB") -> Image.Image:
    """A part of a stored picture in the wanted size."""
    with Image.open(io.BytesIO(data)) as stored:
        if mode == "RGB":  # a big JPEG is decoded smaller, which saves memory
            longest = math.ceil(max(size[0] / (part[2] - part[0]), size[1] / (part[3] - part[1])))
            stored.draft("RGB", (longest, longest))
        upright = ImageOps.exif_transpose(stored).convert(mode)
    sides = (upright.width, upright.height) * 2
    box = [min(max(share, 0.0), 1.0) * side for share, side in zip(part, sides, strict=True)]
    return upright.resize(size, Image.Resampling.BICUBIC, box=(box[0], box[1], box[2], box[3]), reducing_gap=3.0)


def _inside(cover: Box, left: int, top: int) -> tuple[int, int, int, int]:
    """A covered place counted from the corner of the product, as whole pixels."""
    return (
        math.floor(cover[0]) - left,
        math.floor(cover[1]) - top,
        math.ceil(cover[2]) - left,
        math.ceil(cover[3]) - top,
    )


def _by_squares(
    actual: Image.Image, expected: Image.Image, seen: Image.Image, free: Image.Image, side: int
) -> ProductLook:
    grid = actual.width // side, actual.height // side
    if not all(grid):
        return ProductLook()
    whole = (0, 0, grid[0] * side, grid[1] * side)
    means = [one.resize(grid, Image.Resampling.BOX, box=whole) for one in (actual, expected)]
    red, green, blue = ImageChops.difference(*means).split()
    worst = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    full = _full_squares(free, grid, whole)
    numbers = worst.histogram(full)
    return ProductLook(
        squares=_full_squares(seen, grid, whole).histogram()[_OPAQUE],
        compared=sum(numbers),
        different=sum(numbers[TOLERANCE + 1 :]),
        largest=max((level for level, many in enumerate(numbers) if many), default=0),
    )


def _full_squares(mask: Image.Image, grid: tuple[int, int], whole: Box) -> Image.Image:
    """White where a square lies in the mask as a whole."""
    return mask.resize(grid, Image.Resampling.BOX, box=whole).point(lambda level: _OPAQUE if level == _OPAQUE else 0)


def placed(part: Box, place: Box, covers: Iterable[Box], scale: float, *, stands_free: bool) -> Placement | None:
    """A placement on a bigger canvas in the pixels of the finished picture; None when nothing of the photo is there.

    A zoomed-out or moved cutout can leave a side of its box empty: only what is really photo counts.
    """
    (x0, y0, x1, y1), (left, top, right, bottom) = part, place
    if x1 <= x0 or y1 <= y0:
        return None
    across, down = (right - left) / (x1 - x0), (bottom - top) / (y1 - y0)
    cut = max(x0, 0.0), max(y0, 0.0), min(x1, 1.0), min(y1, 1.0)
    if cut[0] >= cut[2] or cut[1] >= cut[3]:
        return None
    here = (
        left + (cut[0] - x0) * across,
        top + (cut[1] - y0) * down,
        left + (cut[2] - x0) * across,
        top + (cut[3] - y0) * down,
    )
    return Placement(cut, _smaller(here, scale), tuple(_smaller(one, scale) for one in covers), stands_free)


def _smaller(box: Box, scale: float) -> Box:
    return box[0] / scale, box[1] / scale, box[2] / scale, box[3] / scale
