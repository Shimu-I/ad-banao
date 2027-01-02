"""Changing the seller's layout in a fix: the entry of a piece, and a free place for its words (P6-04)."""

import copy
from collections.abc import Iterable
from typing import Any

from app.domain.readability import EXTRA, Area, MeasuredAd, TextSpot, drawn_extras

_FARTHEST = 95.0  # percent, as the layout allows
_STEP = 2
_GAP = 1.5  # percent between two pieces


def layout_of(scene: dict[str, Any]) -> dict[str, Any]:
    """A copy of the ad's layout that may be changed."""
    layout = scene.get("layout")
    return copy.deepcopy(layout) if isinstance(layout, dict) else {}


def entry(layout: dict[str, Any], piece: str) -> dict[str, Any] | None:
    """The layout's own entry of a measured piece; an added text is counted as the renderer counts it."""
    if not piece.startswith(EXTRA):
        found = layout.get(piece)
        if not isinstance(found, dict):
            found = layout[piece] = {}
        return found
    drawn = drawn_extras(layout)
    number = int(piece.removeprefix(EXTRA))
    return drawn[number - 1] if number <= len(drawn) else None


def moved(scene: dict[str, Any], picture: MeasuredAd, pieces: Iterable[str]) -> dict[str, Any] | None:
    """The layout with these pieces on the nearest free place: in the safe zone, off the product and other words."""
    layout, changed = layout_of(scene), False
    boxes = {one.piece: one.box for one in picture.texts}
    spots = {one.piece: one for one in picture.texts}
    for piece in pieces:
        spot, place = spots[piece], entry(layout, piece)
        taken = [box for name, box in boxes.items() if name != piece]
        target = _free_place(spot, picture, taken)
        if target is None or place is None or spot.at is None:
            continue
        boxes[piece] = target
        for axis, start, old, new in (
            ("x", spot.at[0], spot.box.left, target.left),
            ("y", spot.at[1], spot.box.top, target.top),
        ):
            if new != old:
                place[axis] = round(min(max(start + new - old, 0), _FARTHEST), 1)
        changed = True
    return {"layout": layout} if changed else None


def _free_place(spot: TextSpot, picture: MeasuredAd, taken: list[Area]) -> Area | None:
    """The free place for the words that is closest to where they are; None when there is none."""
    box, safe = spot.box, picture.safe
    width, height = box.right - box.left, box.bottom - box.top
    blocked = [*taken, *([picture.product] if picture.product else [])]
    best: tuple[float, Area] | None = None
    for left in _starts(box.left, safe.left, safe.right - width):
        for top in _starts(box.top, safe.top, safe.bottom - height):
            distance = (left - box.left) ** 2 + (top - box.top) ** 2
            if best is not None and distance >= best[0]:
                continue
            wide = Area(left - _GAP, top - _GAP, left + width + _GAP, top + height + _GAP)
            if all(wide.common(other).share == 0 for other in blocked):
                best = distance, Area(left, top, left + width, top + height)
    return best[1] if best else None


def _starts(now: float, low: float, high: float) -> list[float]:
    """Where the words may begin on one axis: where they are, when that is allowed, and steps over the whole range."""
    if high < low:
        return []
    steps = [low + _STEP * number for number in range(int((high - low) / _STEP) + 1)]
    return [*([now] if low <= now <= high else []), *steps, high]
