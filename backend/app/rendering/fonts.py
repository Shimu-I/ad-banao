"""The bundled fonts, and text that takes every letter from a font that has it.

DM Sans has no Bangla letters and no taka sign, and Bangla fonts draw Latin letters in another style. So a text is split
into parts by script, and all parts stand on one line. The files are under the SIL Open Font License (fonts/*-OFL.txt).
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import ImageDraw, ImageFont

from app.domain.catalog import Language

LATIN_FONT = "dm-sans"
BANGLA_FONT = "noto-sans-bengali"
_FOLDER = Path(__file__).parent / "fonts"
# Bangla letters, digits and signs (with the taka sign), the danda, and the marks that join or part letters. Spaces and
# punctuation between two of them belong to the Bangla part.
_BANGLA = "\u0980-\u09ff\u0964\u0965\u200c\u200d"
_PARTS = re.compile(rf"[{_BANGLA}]+(?:(?:(?![{_BANGLA}])\W)+[{_BANGLA}]+)*")


@dataclass(frozen=True)
class FontFamily:
    """One bundled font family.

    Attributes:
        family: Its name.
        languages: The languages it is used for.
        files: The file for each weight; a variable font has one file for all.
        axes: The variable font's settings for a size in pixels and a weight; None for a font with fixed weights.
    """

    family: str
    languages: tuple[Language, ...]
    files: Mapping[int, Path]
    axes: Callable[[int, int], list[float]] | None = None


def _all_weights(name: str) -> dict[int, Path]:
    return dict.fromkeys((400, 500, 700), _FOLDER / name)


def _dm_sans_axes(px: int, weight: int) -> list[float]:
    # The first axis is the size the letters are designed for, in points; the canvas is twice the size of the ad.
    return [min(max(px / 2 * 0.5, 9), 40), weight]


def _noto_axes(_: int, weight: int) -> list[float]:
    return [weight, 100]  # the second axis is the width


FONTS: dict[str, FontFamily] = {
    LATIN_FONT: FontFamily("DM Sans", (Language.EN,), _all_weights("DMSans-Variable.ttf"), _dm_sans_axes),
    BANGLA_FONT: FontFamily(
        "Noto Sans Bengali", (Language.BN,), _all_weights("NotoSansBengali-Variable.ttf"), _noto_axes
    ),
    "hind-siliguri": FontFamily(
        "Hind Siliguri",
        (Language.BN,),
        {
            400: _FOLDER / "HindSiliguri-Regular.ttf",
            500: _FOLDER / "HindSiliguri-Medium.ttf",
            700: _FOLDER / "HindSiliguri-Bold.ttf",
        },
    ),
}
"""Every font by its id. An id is never renamed: the playbook (P5-04) and stored designs name fonts by it."""


@dataclass(frozen=True)
class TextFont:
    """A size and weight of text in a Latin and a Bangla font; it measures and draws like one font."""

    size: int
    latin: ImageFont.FreeTypeFont
    bangla: ImageFont.FreeTypeFont
    weight: int

    def runs(self, text: str) -> list[tuple[str, ImageFont.FreeTypeFont]]:
        """The parts of the text in order, each with the font that has its letters."""
        runs, end = [], 0
        for part in _PARTS.finditer(text):
            if part.start() > end:
                runs.append((text[end : part.start()], self.latin))
            runs.append((part.group(0), self.bangla))
            end = part.end()
        if end < len(text):
            runs.append((text[end:], self.latin))
        return runs

    def getlength(self, text: str) -> float:
        """The width of the text in pixels."""
        return sum(font.getlength(part) for part, font in self.runs(text))

    def rise(self, text: str) -> float:
        """How far the text really reaches above the line it stands on; Bangla marks can go beyond the ascent."""
        return max((-font.getbbox(part, anchor="ls")[1] for part, font in self.runs(text)), default=0)

    def draw(self, canvas: ImageDraw.ImageDraw, start: tuple[float, float], text: str, fill: str) -> None:
        """Draw the text with its left end at start, whose second number is the line the letters stand on."""
        x, baseline = start
        for part, font in self.runs(text):
            canvas.text((x, baseline), part, font=font, fill=fill, anchor="ls")
            x += font.getlength(part)

    def draw_below(self, canvas: ImageDraw.ImageDraw, corner: tuple[float, float], text: str, fill: str) -> None:
        """Draw the text with the top left corner of its line at the given place."""
        self.draw(canvas, (corner[0], corner[1] + self.latin.getmetrics()[0]), text, fill)

    def draw_centred(self, canvas: ImageDraw.ImageDraw, start: tuple[float, float], text: str, fill: str) -> None:
        """Draw the text from start to the right, with the middle of its line at start's height."""
        self.draw(canvas, (start[0], start[1] + self.below_middle), text, fill)

    @property
    def below_middle(self) -> float:
        """How far under the middle of a line its letters stand."""
        ascent, descent = self.latin.getmetrics()
        return (ascent - descent) / 2


@lru_cache(maxsize=64)
def text_font(px: int, weight: int, bangla: str = BANGLA_FONT) -> TextFont:
    """The bundled fonts at a size in pixels and a weight (400, 500 or 700).

    Args:
        px: The size; at least one pixel is used.
        weight: How bold.
        bangla: The id of the font for Bangla letters.
    """
    size = max(px, 1)
    return TextFont(size, _load(LATIN_FONT, size, weight), _load(bangla, size, weight), weight)


def _load(font_id: str, px: int, weight: int) -> ImageFont.FreeTypeFont:
    family = FONTS[font_id]
    font = ImageFont.truetype(str(family.files[weight]), px)
    if family.axes:
        font.set_variation_by_axes(family.axes(px, weight))
    return font
