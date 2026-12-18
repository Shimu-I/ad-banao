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

ELEMENTS = ("logo", "headline", "tagline", "price", "button")
MAX_EXTRAS = 6
_MIN_PHOTO_SIZE = 5  # percent of the canvas; a smaller photo box would be invisible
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


def apply_layout(
    base_lay: Mapping[str, Sequence[float]], base_pct: Mapping[str, float], layout: Mapping[str, Any] | None
) -> tuple[dict[str, list[float]], dict[str, float], Overrides]:
    """Return (layout, font sizes, overrides) with the user's changes merged into copies of the defaults."""
    lay = {k: list(v) for k, v in base_lay.items()}
    pct = dict(base_pct)
    ov = Overrides()
    layout = layout if isinstance(layout, dict) else {}

    photo = layout.get("photo")
    if isinstance(photo, dict):
        if photo.get("hidden") is True:
            ov.hidden.add("photo")
        for i, key in enumerate(("x", "y", "w", "h")):
            n = _num(photo.get(key), 0, 100)
            if n is not None and (key in {"x", "y"} or n >= _MIN_PHOTO_SIZE):
                lay["photo"][i] = n
        fx, fy, zoom = _num(photo.get("fx"), 0, 100), _num(photo.get("fy"), 0, 100), _num(photo.get("zoom"), 1, 4)
        if fx is not None or fy is not None or zoom is not None:
            ov.photo_focus = (
                fx if fx is not None else 50.0,
                fy if fy is not None else 50.0,
                zoom if zoom is not None else 1.0,
            )
    for key in ELEMENTS:
        item = layout.get(key)
        if not isinstance(item, dict):
            continue
        if item.get("hidden") is True:
            ov.hidden.add(key)
        for i, name in enumerate(("x", "y")):
            n = _num(item.get(name), 0, 95)
            if n is not None:
                lay[key][i] = n
        n = _num(item.get("w"), 10, 100)
        if n is not None and len(lay[key]) > _WIDTH:
            lay[key][_WIDTH] = n
        n = _num(item.get("fs"), 1.0, 12.0)
        if n is not None:
            pct[key] = n
        color = item.get("color")
        if isinstance(color, str) and _COLOR.match(color):
            ov.colors[key] = color
        fill = item.get("fill")
        if key in ("price", "button") and isinstance(fill, str) and _COLOR.match(fill):
            ov.fills[key] = fill
    bg_color = layout.get("bg_color")
    if isinstance(bg_color, str) and _COLOR.match(bg_color):
        ov.bg_color = bg_color
    ov.panel = layout.get("panel") is not False
    extras = layout.get("extras")
    if isinstance(extras, list):
        for e in extras[:MAX_EXTRAS]:
            if not isinstance(e, dict) or not isinstance(e.get("text"), str) or not e["text"].strip():
                continue
            x, y = _num(e.get("x"), 0, 95), _num(e.get("y"), 0, 95)
            w, fs = _num(e.get("w"), 10, 100), _num(e.get("fs"), 1.0, 12.0)
            color = e.get("color") if isinstance(e.get("color"), str) and _COLOR.match(e["color"]) else None
            ov.extras.append(
                {
                    "text": e["text"].strip()[:200],
                    "x": x if x is not None else 10,
                    "y": y if y is not None else 50,
                    "w": w if w is not None else 40,
                    "fs": fs if fs is not None else 2.4,
                    "color": color,
                }
            )
    return lay, pct, ov
