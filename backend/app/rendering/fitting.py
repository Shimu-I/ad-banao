"""Finds the biggest text that fits a box: smaller letters first, and "..." only as a last resort."""

import unicodedata
from dataclasses import dataclass

from app.rendering.fonts import BANGLA_FONT, TextFont, text_font

MIN_SHRINK = 0.55
"""The smallest size of a text, as a part of the wanted one. Smaller words could not be read on a phone."""
SHRINK_STEP = 0.94
_JOINERS = ("\u09cd", "\u200d")  # Bangla: the letter after one of these is part of the same shape


@dataclass(frozen=True)
class TextStyle:
    """How a text should look when there is enough room.

    Attributes:
        px: The size in pixels.
        weight: How bold.
        leading: The height of a line, as a factor of the size.
        bangla: The id of the font for Bangla letters.
    """

    px: int
    weight: int
    leading: float
    bangla: str = BANGLA_FONT


def fit(text: str, style: TextStyle, width: float, height: float) -> tuple[TextFont, list[str], float]:
    """The biggest size, down to a floor, at which the wrapped text fits the box.

    At the floor a word that is still wider than the box goes on in the next line, and lines without room are cut.

    Args:
        text: The words.
        style: The wanted size, and the look.
        width: The width of the box.
        height: Its height.

    Returns:
        The font, the lines and the height of a line.
    """
    size = float(style.px)
    while True:
        font = text_font(round(size), style.weight, style.bangla)
        lines = _lines(text, font, width)
        line_h = round(size) * style.leading
        narrow = all(font.getlength(line) <= width for line in lines)
        if (narrow and len(lines) * line_h <= height) or size <= style.px * MIN_SHRINK:
            break
        size *= SHRINK_STEP
    if not narrow:
        lines = _lines(" ".join(part for word in text.split() for part in _broken(word, font, width)), font, width)
    max_lines = max(int(height // line_h), 1)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and font.getlength(last + "...") > width:
            last = _without_last_letter(last).rstrip()
        lines[-1] = last + "..."
    return font, lines, line_h


def _lines(text: str, font: TextFont, width: float) -> list[str]:
    lines: list[str] = []
    line = ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if font.getlength(trial) <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def _broken(word: str, font: TextFont, width: float) -> list[str]:
    """The word in parts that each fit the width; one part when all of it does."""
    parts = []
    while font.getlength(word) > width:
        part = word
        while font.getlength(part) > width and (shorter := _without_last_letter(part)):
            part = shorter
        parts.append(part)
        word = word[len(part) :]
    return [*parts, word] if word else parts


def _without_last_letter(text: str) -> str:
    """The text without its last letter; in Bangla a letter goes with its vowel signs and the letters joined to it."""
    start = len(text) - 1
    while start > 0 and (_belongs_to_the_letter_before(text[start]) or text[start - 1] in _JOINERS):
        start -= 1
    return text[: max(start, 0)]


def _belongs_to_the_letter_before(char: str) -> bool:
    return char in _JOINERS or unicodedata.category(char).startswith("M")
