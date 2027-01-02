"""Comparing the words of an ad with what a reader (OCR) saw in its picture (P6-05, ADR 0060)."""

import difflib
import unicodedata
from typing import Any

from app.domain.ads import scene_text
from app.domain.catalog import Language
from app.domain.readability import EXTRA, drawn_extras

LIKENESS = 0.85
"""From here on two texts count as the same. Tesseract mixes up a letter here and there in words that are clear."""

_FIELDS = {"button": "cta"}  # a piece is called like its field of the scene, except for this one
_BANGLA = range(0x0980, 0x0A00)
_SIGN_IS_READ_AS = 2  # letters; no language file of Tesseract knows the taka sign


def words_of(scene: dict[str, Any], piece: str) -> str:
    """The words that the ad should show in a piece; empty when it has none."""
    if not piece.startswith(EXTRA):
        return scene_text(scene, _FIELDS.get(piece, piece)) or ""
    extras, number = drawn_extras(scene.get("layout")), int(piece.removeprefix(EXTRA))
    return str(extras[number - 1]["text"]) if number <= len(extras) else ""


def languages_of(text: str) -> list[Language]:
    """The languages a reader needs for this text. One that is not needed makes it read worse."""
    bangla = any(ord(one) in _BANGLA for one in _letters(text, digits=False))
    latin = any("LATIN" in unicodedata.name(one, "") for one in text)
    return [*([Language.BN] if bangla else []), *([Language.EN] if latin or not bangla else [])]


def likeness(read: str, words: str) -> float:
    """How much of two texts is the same, from 0 to 1. Case, spaces, stops and the kind of digits do not count."""
    seen, wanted = _letters(read), _letters(words)
    strays = range(_SIGN_IS_READ_AS + 1) if _starts_with_a_sign(words) else range(1)
    return max(difflib.SequenceMatcher(None, seen[skip:], wanted, autojunk=False).ratio() for skip in strays)


def _starts_with_a_sign(words: str) -> bool:
    return unicodedata.category(words.lstrip()[:1] or " ") == "Sc"


def _letters(text: str, *, digits: bool = True) -> str:
    """The letters, vowel signs and digits of a text, written in one way; with digits=False those stay as they are."""
    plain = unicodedata.normalize("NFC", text).casefold()
    if digits:
        plain = "".join(str(unicodedata.digit(one, one)) for one in plain)
    return "".join(one for one in plain if unicodedata.category(one)[0] in "LMN")
