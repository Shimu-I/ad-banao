"""Finds the colours of a logo, so that a seller does not have to know them.

K-means with 5 groups on a small copy of the picture. Distances are measured in OKLab, where they follow the eye.
Nothing is random: the same logo always gives the same colours.
"""

import io
import math
from collections import Counter
from collections.abc import Iterable

from PIL import Image

from app.domain.palette import MAX_SWATCHES, from_hex

THUMBNAIL_SIDE = 64
_OPAQUE = 128  # of 255; a pixel that is more transparent has no colour of its own
_ROUNDS = 20
_SMALLEST_SHARE = 0.02  # of the pixels; less is the soft edge of a shape, not a colour of the logo
_ALIKE = 0.08  # two colours closer than this look like one

_Point = tuple[float, float, float]
_Pixels = list[tuple[str, _Point, int]]  # colour, its place in OKLab, how many pixels have it


def logo_colors(data: bytes) -> list[str]:
    """The colours of a logo as #rrggbb, the most common first.

    Args:
        data: A picture that `app.domain.images.inspect_image` accepted.

    Returns:
        1 to 5 colours that look different from each other; none when the whole picture is transparent.
    """
    pixels = [(colour, _place(colour), count) for colour, count in sorted(_pixels(data).items())]
    total = sum(count for _, _, count in pixels)
    groups = sorted(_groups(pixels), key=_size, reverse=True)
    found: list[tuple[str, _Point]] = []
    for group in groups:
        if _size(group) < total * _SMALLEST_SHARE:
            continue
        colour, place, _ = max(group, key=lambda pixel: pixel[2])
        if all(math.dist(place, other) >= _ALIKE for _, other in found):
            found.append((colour, place))
    return [colour for colour, _ in found]


def _pixels(data: bytes) -> Counter[str]:
    """How many pixels of the small copy have each colour.

    The copy takes single pixels and mixes none: a mixture of red and white would add a pink that the logo has not.
    """
    with Image.open(io.BytesIO(data)) as source:
        source.draft("RGB", (THUMBNAIL_SIDE * 8, THUMBNAIL_SIDE * 8))
        source.thumbnail((THUMBNAIL_SIDE, THUMBNAIL_SIDE), Image.Resampling.NEAREST)
        small = source.convert("RGBA")
    raw = small.tobytes()
    found: Counter[str] = Counter()
    for start in range(0, len(raw), 4):
        if raw[start + 3] >= _OPAQUE:
            found["#" + raw[start : start + 3].hex()] += 1
    return found


def _place(colour: str) -> _Point:
    known = from_hex(colour)
    angle = math.radians(known.hue)
    return known.lightness, known.chroma * math.cos(angle), known.chroma * math.sin(angle)


def _groups(pixels: _Pixels) -> list[_Pixels]:
    """K-means: each pixel belongs to the nearest centre, and each centre moves to the middle of its pixels."""
    centres = _first_centres(pixels)
    groups: list[_Pixels] = []
    for _ in range(_ROUNDS):
        groups = [[] for _ in centres]
        for pixel in pixels:
            nearest = min(range(len(centres)), key=lambda number: math.dist(pixel[1], centres[number]))
            groups[nearest].append(pixel)
        groups = [group for group in groups if group]
        moved = [_middle(group) for group in groups]
        if moved == centres:
            break
        centres = moved
    return groups


def _first_centres(pixels: _Pixels) -> list[_Point]:
    """Start with the most common colour, then add the colour that is far from the others and has many pixels."""
    if not pixels:
        return []
    centres = [max(pixels, key=lambda pixel: pixel[2])[1]]
    while len(centres) < MAX_SWATCHES:
        gain, place = max(
            (count * min(math.dist(place, centre) for centre in centres) ** 2, place) for _, place, count in pixels
        )
        if gain == 0:
            break
        centres.append(place)
    return centres


def _middle(group: _Pixels) -> _Point:
    size = _size(group)

    def mean(values: Iterable[float]) -> float:
        return math.fsum(values) / size

    return (
        mean(place[0] * count for _, place, count in group),
        mean(place[1] * count for _, place, count in group),
        mean(place[2] * count for _, place, count in group),
    )


def _size(group: _Pixels) -> int:
    return sum(count for _, _, count in group)
