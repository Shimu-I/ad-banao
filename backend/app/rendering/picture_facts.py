"""Measures what a painted background looks like: its tone, its strong colours, and a fingerprint of its shapes."""

import io
from collections import Counter
from itertools import pairwise

from PIL import Image

from app.domain.backdrops import PictureFacts, colour_family
from app.domain.palette import from_hex

_SAMPLE = 24  # pixels on each side: enough for tone and colours of a soft picture
_DARK, _LIGHT = 0.65, 0.72  # mean lightness; the darkest ground of a light ad has 0.88, the lightest of a dark one 0.53
_STRONG = 1 / 3  # of the picture
_PRINT = 8  # comparisons on each side


def picture_facts(data: bytes) -> PictureFacts:
    """Look at a picture that Pillow can read."""
    with Image.open(io.BytesIO(data)) as source:
        picture = source.convert("RGB")
    sample = picture.resize((_SAMPLE, _SAMPLE), Image.Resampling.BOX).tobytes()
    colours = [f"#{sample[at : at + 3].hex()}" for at in range(0, len(sample), 3)]
    mean = sum(from_hex(colour).lightness for colour in colours) / len(colours)
    counted = Counter(colour_family(colour) for colour in colours)
    return PictureFacts(
        dark=True if mean < _DARK else False if mean > _LIGHT else None,
        strong_families=frozenset(one for one, many in counted.items() if one and many >= _STRONG * len(colours)),
        fingerprint=_fingerprint(picture),
    )


def _fingerprint(picture: Image.Image) -> str:
    """A difference hash: for 8 x 8 places, whether it gets darker to the right, and whether it gets darker downwards.

    Both directions, because a soft picture may change in one only. A copy of another size has the same one.
    """
    grey = picture.convert("L")
    across = _falls(grey) + _falls(grey.transpose(Image.Transpose.TRANSPOSE))
    return f"{int(across, 2):032x}"


def _falls(grey: Image.Image) -> str:
    pixels = grey.resize((_PRINT + 1, _PRINT), Image.Resampling.BOX).tobytes()
    rows = (pixels[start : start + _PRINT + 1] for start in range(0, len(pixels), _PRINT + 1))
    return "".join("1" if left > right else "0" for row in rows for left, right in pairwise(row))
