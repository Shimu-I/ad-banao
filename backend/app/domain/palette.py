"""Derives the colours of an ad from a few swatches, so that every text on it can be read.

Colours are changed in OKLCH: its lightness follows the eye, so a colour can get darker or lighter and stay the same
colour. Readability is the contrast of WCAG 2.2, measured on the final #rrggbb values.
"""

import math
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Protocol

MAX_SWATCHES = 5
HIGHEST_CONTRAST = math.sqrt(21)
"""Black or white reaches this contrast, about 4.58, on any colour. More cannot be promised."""

_HEX = re.compile(r"#[0-9a-f]{6}")
_GREY = 0.04  # below this chroma a colour looks grey, and its hue means nothing
_TINT = 0.02  # the chroma of a ground or a text that only hints at a colour
_FARTHEST_TURN = 15.0  # degrees; further round, gold turns into green or pink
_LIGHT, _DARK = 0.97, 0.22  # the lightness of light and dark tints
_SURFACE_STEP = 0.04
_LINEAR_BELOW = 0.0031308  # sRGB stores less light than this in a straight line
_ROUNDING = 0.0001
_STEPS = 100  # how finely a lightness is searched


class PaletteRules(Protocol):
    """The part of the playbook that this module needs (app.ai.playbook.model.PaletteRules)."""

    @property
    def body_contrast(self) -> float:
        """The lowest contrast of normal text."""

    @property
    def large_contrast(self) -> float:
        """The lowest contrast of large text and of the accent."""

    @property
    def occasion_share(self) -> float:
        """How much of the accent comes from the occasion, from 0 to 1."""


@dataclass(frozen=True)
class Palette:
    """The colours of an ad by what they are for, as #rrggbb.

    Attributes:
        background: Behind the whole ad.
        surface: A panel on the background, a little different from it.
        text: Words on the background or the surface.
        accent: The button and the badges; also large words on the background or the surface.
        on_accent: Words on the accent.
    """

    background: str
    surface: str
    text: str
    accent: str
    on_accent: str


@dataclass(frozen=True)
class Oklch:
    """A colour by lightness (0 to 1), chroma (0 is grey) and hue (degrees)."""

    lightness: float
    chroma: float
    hue: float


def derive_palette(swatches: Sequence[str], rules: PaletteRules, occasion: Sequence[str] = ()) -> Palette:
    """The palette for a brand's colours, or for a look's when the brand has none.

    The first swatch is the background and the strongest of the others the accent; one strong colour alone is the accent
    on a light tint of itself. With an occasion, its swatches take these places and the brand's accent is blended in.

    Args:
        swatches: 1 to 5 colours as #rrggbb, the main one first.
        rules: The contrasts to keep and the share of the occasion.
        occasion: The colours of an occasion, in the same form, or nothing.

    Raises:
        ValueError: A colour is not #rrggbb, there are none or too many, or the rules ask for too much contrast.
    """
    if max(rules.body_contrast, rules.large_contrast) > HIGHEST_CONTRAST:
        raise ValueError(f"no colour can promise a contrast above {HIGHEST_CONTRAST:.2f}")
    background, accent, others = _parts(_checked(swatches))
    if occasion:
        brand_accent = accent
        background, accent, others = _parts(_checked(occasion))
        accent = blend(brand_accent, accent, rules.occasion_share)

    dark_text = contrast("#000000", background) >= contrast("#ffffff", background)
    surface = _surface(background, dark_text=dark_text, needed=rules.body_contrast)
    grounds = (background, surface)
    readable = [colour for colour in others if _lowest(colour, grounds) >= rules.body_contrast]
    text = max(readable, key=lambda colour: _lowest(colour, grounds), default=None)
    if text is None:
        text = _readable(_tint(from_hex(background), light=not dark_text), grounds, rules.body_contrast)
    final_accent = _readable(accent, grounds, rules.large_contrast)
    return Palette(background, surface, text, final_accent, _on(final_accent, (background, text), rules.body_contrast))


def contrast(one: str, other: str) -> float:
    """The contrast of two colours as WCAG 2.2 defines it, from 1 (the same) to 21 (black and white)."""
    darker, lighter = sorted((_luminance(one), _luminance(other)))
    return (lighter + 0.05) / (darker + 0.05)


def blend(one: Oklch, other: Oklch, share: float) -> Oklch:
    """A colour between two that still looks like the other one, the occasion's.

    Lightness and chroma are mixed. The hue moves on the short way round, but at most 15 degrees from the other colour:
    halfway between a blue brand and the gold of Eid lies a green that is neither. A grey takes the other's hue.

    Args:
        one: The colour at share 0.
        other: The colour at share 1.
        share: How much of the other colour is in it.
    """
    turn = (other.hue - one.hue + 180) % 360 - 180
    if one.chroma < _GREY:
        hue = other.hue
    elif other.chroma < _GREY:
        hue = one.hue
    else:
        back = min(max(turn * (1 - share), -_FARTHEST_TURN), _FARTHEST_TURN)
        hue = (other.hue - back) % 360
    return Oklch(
        one.lightness + (other.lightness - one.lightness) * share, one.chroma + (other.chroma - one.chroma) * share, hue
    )


def from_hex(colour: str) -> Oklch:
    """Read a #rrggbb colour."""
    red, green, blue = _linear(colour)
    # Björn Ottosson's matrices for OKLab: https://bottosson.github.io/posts/oklab/
    long = math.cbrt(0.4122214708 * red + 0.5363325363 * green + 0.0514459929 * blue)
    medium = math.cbrt(0.2119034982 * red + 0.6806995451 * green + 0.1073969566 * blue)
    short = math.cbrt(0.0883024619 * red + 0.2817188376 * green + 0.6299787005 * blue)
    a = 1.9779984951 * long - 2.4285922050 * medium + 0.4505937099 * short
    b = 0.0259040371 * long + 0.7827717662 * medium - 0.8086757660 * short
    lightness = 0.2104542553 * long + 0.7936177850 * medium - 0.0040720468 * short
    return Oklch(lightness, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360)


def to_hex(colour: Oklch) -> str:
    """Write a colour as #rrggbb. One that no screen can show gets as much less chroma as it needs."""
    if not _shown(_to_linear(colour)):
        low, high = 0.0, colour.chroma
        for _ in range(20):
            middle = (low + high) / 2
            low, high = (middle, high) if _shown(_to_linear(replace(colour, chroma=middle))) else (low, middle)
        colour = replace(colour, chroma=low)
    return "#" + "".join(f"{_encoded(channel):02x}" for channel in _to_linear(colour))


def _checked(swatches: Sequence[str]) -> list[str]:
    """The swatches in small letters, each once."""
    if not 1 <= len(swatches) <= MAX_SWATCHES:
        raise ValueError(f"a palette needs 1 to {MAX_SWATCHES} swatches, not {len(swatches)}")
    found = list(dict.fromkeys(swatch.lower() for swatch in swatches))
    for swatch in found:
        if not _HEX.fullmatch(swatch):
            raise ValueError(f"{swatch!r} is not a colour such as #1a2b3c")
    return found


def _parts(swatches: list[str]) -> tuple[str, Oklch, list[str]]:
    """The background, the accent before it is made readable, and the swatches that are left."""
    first, *others = swatches
    if not others:
        only = from_hex(first)
        return (first if only.chroma < _GREY else to_hex(_tint(only, light=True))), only, []
    accent = max(others, key=lambda colour: from_hex(colour).chroma)
    return first, from_hex(accent), [colour for colour in others if colour != accent]


def _tint(colour: Oklch, *, light: bool) -> Oklch:
    return Oklch(_LIGHT if light else _DARK, min(colour.chroma, _TINT), colour.hue)


def _surface(background: str, *, dark_text: bool, needed: float) -> str:
    """The background moved a little away from the text's lightness, or towards it where there is no room."""
    colour = from_hex(background)
    away = _SURFACE_STEP if dark_text else -_SURFACE_STEP
    lightness = colour.lightness + away
    if not 0 <= lightness <= 1:
        lightness = colour.lightness - away
    surface = to_hex(replace(colour, lightness=lightness))
    return surface if contrast("#000000" if dark_text else "#ffffff", surface) >= needed else background


def _readable(colour: Oklch, grounds: Iterable[str], needed: float) -> str:
    """The colour with the smallest change of lightness that gives it enough contrast with every ground."""
    grounds = tuple(grounds)

    def enough(candidate: str) -> bool:
        return _lowest(candidate, grounds) >= needed

    unchanged = to_hex(colour)
    return unchanged if enough(unchanged) else _nearest(colour, enough)


def _nearest(colour: Oklch, enough: Callable[[str], bool]) -> str:
    levels = sorted((step / _STEPS for step in range(_STEPS + 1)), key=lambda level: abs(level - colour.lightness))
    candidates = (to_hex(replace(colour, lightness=level)) for level in levels)
    return next(candidate for candidate in candidates if enough(candidate))


def _on(accent: str, preferred: Iterable[str], needed: float) -> str:
    """The colour for words on the accent: one that the ad already has, or else a tint of the accent."""
    for colour in preferred:
        if contrast(colour, accent) >= needed:
            return colour
    light = contrast("#ffffff", accent) >= contrast("#000000", accent)
    return _readable(_tint(from_hex(accent), light=light), (accent,), needed)


def _lowest(colour: str, grounds: Iterable[str]) -> float:
    return min(contrast(colour, ground) for ground in grounds)


def _luminance(colour: str) -> float:
    red, green, blue = _linear(colour)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _linear(colour: str) -> tuple[float, float, float]:
    """The amounts of red, green and blue light, from 0 to 1."""
    red, green, blue = (_decoded(int(colour[start : start + 2], 16) / 255) for start in (1, 3, 5))
    return red, green, blue


def _decoded(channel: float) -> float:
    return channel / 12.92 if channel <= _LINEAR_BELOW * 12.92 else ((channel + 0.055) / 1.055) ** 2.4


def _encoded(light: float) -> int:
    light = min(max(light, 0.0), 1.0)
    channel = light * 12.92 if light <= _LINEAR_BELOW else 1.055 * light ** (1 / 2.4) - 0.055
    return round(channel * 255)


def _to_linear(colour: Oklch) -> tuple[float, float, float]:
    a = colour.chroma * math.cos(math.radians(colour.hue))
    b = colour.chroma * math.sin(math.radians(colour.hue))
    long = (colour.lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    medium = (colour.lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    short = (colour.lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (
        4.0767416621 * long - 3.3077115913 * medium + 0.2309699292 * short,
        -1.2684380046 * long + 2.6097574011 * medium - 0.3413193965 * short,
        -0.0041960863 * long - 0.7034186147 * medium + 1.7076147010 * short,
    )


def _shown(light: tuple[float, float, float]) -> bool:
    """Whether a screen can show it, give or take a rounding error."""
    return all(-_ROUNDING <= channel <= 1 + _ROUNDING for channel in light)
