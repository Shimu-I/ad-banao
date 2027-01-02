"""The user's own placement of the pieces of an ad (moved, resized, recoloured, hidden, extra text).

The saved layout is a small dictionary, all numbers are percentages of the picture, the same units as the
editor on the create page and the default LAYOUTS:

    {"photo": {"x":0,"y":0,"w":44,"h":100},
     "headline": {"x":50,"y":22,"w":46,"fs":4.2,"color":"#112233"},
     "price": {"hidden": true},
     "panel": true,
     "extras": [{"id":"a1","text":"Free delivery","x":50,"y":90,"w":40,"fs":2.4,"color":"#ffffff"}]}

Anything missing falls back to the default. Bad values are ignored instead of breaking the picture.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, TypedDict

ELEMENTS = ("logo", "badge", "headline", "tagline", "price", "button", "contact")
# Where a user's numbers stop, all in percent. The render spec tells the editor the same ones.
MAX_EXTRAS = 6
MAX_EXTRA_TEXT = 200  # characters
MAX_POSITION = 95.0  # a piece further out would leave the picture
MIN_TEXT_WIDTH = 10.0
MIN_FONT_SIZE, MAX_FONT_SIZE = 1.0, 12.0
MIN_PHOTO_SIZE = 5.0  # a smaller photo box would be invisible
MAX_ZOOM = 4.0
_WIDTH = 2  # index of the width in a [x, y, w(, h)] box
_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


class ExtraText(TypedDict):
    """One extra line of text the user added, in percentages of the picture."""

    text: str
    x: float
    y: float
    w: float
    fs: float
    color: str | None


@dataclass
class Overrides:
    """The user's changes to the standard layout: hidden parts, colours, background, photo focus and extra texts."""

    hidden: set[str] = field(default_factory=set)
    colors: dict[str, str] = field(default_factory=dict)
    fills: dict[str, str] = field(default_factory=dict)  # price badge / button background
    bg_color: str | None = None
    panel: bool = True
    photo_focus: tuple[float, float, float] | None = None  # (x %, y %, zoom): which part of the photo shows
    extras: list[ExtraText] = field(default_factory=list)


def _num(value: object, low: float, high: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return min(max(float(value), low), high)


def _or(value: float | None, default: float) -> float:
    return default if value is None else value


def _color(value: object) -> str | None:
    return value if isinstance(value, str) and _COLOR.match(value) else None


def apply_layout(
    base_lay: Mapping[str, Sequence[float]], base_pct: Mapping[str, float], layout: Mapping[str, Any] | None
) -> tuple[dict[str, list[float]], dict[str, float], Overrides]:
    """Return (layout, font sizes, overrides) with the user's changes merged into copies of the defaults."""
    lay = {k: list(v) for k, v in base_lay.items()}
    pct = dict(base_pct)
    ov = Overrides()
    layout = layout if isinstance(layout, dict) else {}

    if isinstance(layout.get("photo"), dict):
        _place_photo(layout["photo"], lay["photo"], ov)
    for key in ELEMENTS:
        if key in lay and isinstance(layout.get(key), dict):
            _place_element(key, layout[key], lay[key], ov)
            size = _num(layout[key].get("fs"), MIN_FONT_SIZE, MAX_FONT_SIZE)
            if size is not None:
                pct[key] = size
    ov.bg_color = _color(layout.get("bg_color"))
    ov.panel = layout.get("panel") is not False
    extras = layout.get("extras")
    if isinstance(extras, list):
        ov.extras = [line for line in map(_extra, extras[:MAX_EXTRAS]) if line is not None]
    return lay, pct, ov


def _place_photo(photo: Mapping[str, Any], box: list[float], ov: Overrides) -> None:
    """Move and resize the photo's box in place, and note whether it is hidden and which part of it shows."""
    if photo.get("hidden") is True:
        ov.hidden.add("photo")
    for i, key in enumerate(("x", "y", "w", "h")):
        n = _num(photo.get(key), 0, 100)
        if n is not None and (key in {"x", "y"} or n >= MIN_PHOTO_SIZE):
            box[i] = n
    fx, fy, zoom = _num(photo.get("fx"), 0, 100), _num(photo.get("fy"), 0, 100), _num(photo.get("zoom"), 1, MAX_ZOOM)
    if (fx, fy, zoom) != (None, None, None):
        ov.photo_focus = (_or(fx, 50.0), _or(fy, 50.0), _or(zoom, 1.0))


def _place_element(key: str, item: Mapping[str, Any], box: list[float], ov: Overrides) -> None:
    """Move one piece in place (and widen it, when it has a width), and note whether it is hidden and its colours."""
    if item.get("hidden") is True:
        ov.hidden.add(key)
    box[0] = _or(_num(item.get("x"), 0, MAX_POSITION), box[0])
    box[1] = _or(_num(item.get("y"), 0, MAX_POSITION), box[1])
    if len(box) > _WIDTH:
        box[_WIDTH] = _or(_num(item.get("w"), MIN_TEXT_WIDTH, 100), box[_WIDTH])
    if color := _color(item.get("color")):
        ov.colors[key] = color
    if key in {"price", "button", "badge"} and (fill := _color(item.get("fill"))):
        ov.fills[key] = fill


def _extra(item: object) -> ExtraText | None:
    """One added line of text with the missing numbers filled in, or None when it has no text or is hidden."""
    if not isinstance(item, dict) or item.get("hidden") is True:
        return None
    text = item.get("text")
    if not isinstance(text, str) or not text.strip():
        return None
    return {
        "text": text.strip()[:MAX_EXTRA_TEXT],
        "x": _or(_num(item.get("x"), 0, MAX_POSITION), 10),
        "y": _or(_num(item.get("y"), 0, MAX_POSITION), 50),
        "w": _or(_num(item.get("w"), MIN_TEXT_WIDTH, 100), 40),
        "fs": _or(_num(item.get("fs"), MIN_FONT_SIZE, MAX_FONT_SIZE), 2.4),
        "color": _color(item.get("color")),
    }
