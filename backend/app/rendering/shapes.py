"""Draws the objects of a background: lanterns, a moon, garlands, leaves, flowers, confetti, candles, pencils (P6-11).

An image model draws such things badly, so it paints only light and texture, and these clean shapes lie over the
background. They use the colours of the ad, keep out of the places that are taken, and are the same for the same seed.
One that finds no room is left out.

Lengths are pixels of the canvas. Each shape is drawn on a small tile of its own at twice that size, so its edges stay
smooth after the canvas is scaled down.
"""

import hashlib
import math
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from PIL import Image, ImageColor, ImageDraw

from app.domain.palette import Palette, from_hex

Box = tuple[float, float, float, float]
"""Left, top, right and bottom."""
Point = tuple[float, float]

_FINE = 2  # how much bigger a tile is drawn than it is shown
_AIR = 0.012  # of the short side: between a shape and what is next to it
_COLUMNS = 60  # places along an edge that are tried
_TURN = 2 * math.pi
_MOST_LANTERNS, _MOST_FLOWERS = 4, 7
_SMALLEST_LANTERN = 40  # pixels: a smaller one is only a speck
_BESIDE = 0.12  # of the short side: how far from a taken corner a twig begins
_WIDEST = 0.68  # where a petal is broadest, as a part of its length


class Shape(StrEnum):
    """The objects that can be drawn. A stored ad names them by these words."""

    LANTERNS = "lanterns"
    MOON = "moon"
    GARLANDS = "garlands"
    LEAVES = "leaves"
    FLOWERS = "flowers"
    CONFETTI = "confetti"
    CANDLES = "candles"
    PENCILS = "pencils"


@dataclass(frozen=True)
class Inks:
    """The colours of the shapes, mixed from those of the ad.

    Attributes:
        main: The accent.
        strong: Nearer to the words.
        soft: Nearer to the ground.
        light: For what shines or is pale, also in a dark ad.
        dark: For what is dark, also in a light ad.
    """

    main: str
    strong: str
    soft: str
    light: str
    dark: str

    @classmethod
    def of(cls, palette: Palette) -> "Inks":
        """Five colours that belong together."""
        dark, light = sorted((palette.background, palette.text), key=lambda colour: from_hex(colour).lightness)
        return cls(
            main=palette.accent,
            strong=_mixed(palette.accent, palette.text, 0.35),
            soft=_mixed(palette.accent, palette.background, 0.45),
            light=_mixed(palette.accent, light, 0.75),
            dark=_mixed(palette.accent, dark, 0.75),
        )

    def flags(self, first: int) -> tuple[str, str, str, str]:
        """Three colours for flags in turn, beginning with one of them, and that of their string."""
        turn = (self.main, self.soft, self.strong) * 2
        return turn[first], turn[first + 1], turn[first + 2], self.strong


@dataclass(frozen=True)
class Space:
    """Where shapes may be on a page.

    Attributes:
        edge: The rectangle they hang from and stand on: the picture, or the frame in it.
        taken: The boxes they keep out of.
    """

    edge: Box
    taken: Sequence[Box]


@dataclass
class Room:
    """The canvas with the places that are taken.

    Attributes:
        image: The canvas.
        edge: The rectangle that shapes hang from and stand on: the picture, or the frame in it.
        taken: Where no shape may be.
        chance: Numbers from 0 to 1 that depend on the seed.
        inks: The colours.
    """

    image: Image.Image
    edge: Box
    taken: list[Box]
    chance: Iterator[float]
    inks: Inks
    short: int = field(init=False)
    air: float = field(init=False)

    def __post_init__(self) -> None:
        """Work out the measures that everything is scaled by."""
        self.short = min(self.image.size)
        self.air = self.short * _AIR

    def between(self, low: float, high: float) -> float:
        """A number that depends on the seed."""
        return low + (high - low) * next(self.chance)

    def is_free(self, box: Box) -> bool:
        """Whether nothing is in the box or right beside it. A part outside the picture does not matter."""
        air = self.air
        return not any(
            box[0] - air < other[2] and box[2] + air > other[0] and box[1] - air < other[3] and box[3] + air > other[1]
            for other in self.taken
        )

    def depth(self, left: float, right: float, *, below: bool) -> float:
        """How far a shape between two x can reach: down from the upper edge, or with `below` up from the lower one."""
        air, (_, top, _, bottom) = self.air, self.edge
        found = bottom - top
        for box in self.taken:
            if left - air < box[2] and right + air > box[0]:
                found = min(found, bottom - box[3] - air if below else box[1] - air - top)
        return found

    def places(self, width: float) -> list[float]:
        """Left ends for something of this width along an edge, those near the sides first."""
        left, right = self.edge[0] + self.air, self.edge[2] - self.air - width
        if right < left:
            return []
        steps = [left + (right - left) * number / _COLUMNS for number in range(_COLUMNS + 1)]
        middle, span = (left + right) / 2, max(right - left, 1)
        return sorted(steps, key=lambda at: self.between(0, 0.5) - abs(at - middle) / span)

    def pen(self, box: Box) -> "Pen":
        """A pen for a tile over this box, which is taken from now on."""
        self.taken.append(box)
        return Pen.over(box)


@dataclass
class Pen:
    """Draws on a clear tile. Points are those of the canvas."""

    tile: Image.Image
    draw: ImageDraw.ImageDraw
    left: int
    top: int

    @classmethod
    def over(cls, box: Box) -> "Pen":
        """A tile that covers the box."""
        left, top = math.floor(box[0]), math.floor(box[1])
        size = (math.ceil(box[2]) - left) * _FINE, (math.ceil(box[3]) - top) * _FINE
        tile = Image.new("RGBA", (max(size[0], 1), max(size[1], 1)), (0, 0, 0, 0))
        return cls(tile, ImageDraw.Draw(tile), left, top)

    def polygon(self, points: Sequence[Point], colour: str) -> None:
        """A filled outline."""
        self.draw.polygon([self._on_tile(point) for point in points], fill=colour)

    def disc(self, centre: Point, radius: float, colour: str) -> None:
        """A filled circle."""
        self.oval((centre[0] - radius, centre[1] - radius, centre[0] + radius, centre[1] + radius), colour)

    def oval(self, box: Box, colour: str) -> None:
        """A filled ellipse."""
        self.draw.ellipse((*self._on_tile(box[:2]), *self._on_tile(box[2:])), fill=colour)

    def block(self, box: Box, colour: str, radius: float = 0) -> None:
        """A rectangle, with round corners if there is a radius."""
        corners = (*self._on_tile(box[:2]), *self._on_tile(box[2:]))
        self.draw.rounded_rectangle(corners, radius * _FINE, fill=colour)

    def line(self, points: Sequence[Point], width: float, colour: str) -> None:
        """A line with round joints."""
        thick = max(round(width * _FINE), 1)
        self.draw.line([self._on_tile(point) for point in points], fill=colour, width=thick, joint="curve")

    def lay_on(self, image: Image.Image) -> None:
        """Put the tile on the canvas."""
        size = self.tile.width // _FINE, self.tile.height // _FINE
        shown = self.tile.resize(size, Image.Resampling.BOX)
        image.paste(shown, (self.left, self.top), shown)

    def _on_tile(self, point: Point) -> Point:
        return (point[0] - self.left) * _FINE, (point[1] - self.top) * _FINE


def draw_shapes(image: Image.Image, shapes: Sequence[Shape], seed: int, palette: Palette, space: Space) -> None:
    """Draw the shapes on the canvas, each in the room that the ones before it left.

    Args:
        image: The canvas; it is changed.
        shapes: What to draw, the most important one first.
        seed: Chooses places and sizes.
        palette: The colours of the ad.
        space: Where they may be.
    """
    room = Room(image, space.edge, list(space.taken), iter(()), Inks.of(palette))
    for shape in shapes:
        room.chance = _chance(f"{shape} {seed}")
        _DRAWN[shape](room)


def _chance(seed: str) -> Iterator[float]:
    """Numbers from 0 to 1 that look random and are the same for the same seed."""
    block = 0
    while True:
        for byte in hashlib.sha256(f"{seed} {block}".encode()).digest():
            yield byte / 255
        block += 1


def _mixed(one: str, other: str, part: float) -> str:
    """The first colour with a part of the second."""
    pairs = zip(ImageColor.getrgb(one)[:3], ImageColor.getrgb(other)[:3], strict=True)
    return "#{:02x}{:02x}{:02x}".format(*(round(a + (b - a) * part) for a, b in pairs))


def _from(start: Point, angle: float, length: float) -> Point:
    return start[0] + math.cos(angle) * length, start[1] + math.sin(angle) * length


# --- hanging from the upper edge --------------------------------------------------------------------------------------


def _lanterns(room: Room) -> None:
    """Up to four lanterns on strings, big ones first."""
    hung = 0
    for part in (0.19, 0.16, 0.13, 0.13, 0.1, 0.1, 0.08, 0.065, 0.05, 0.04):
        width = room.short * part
        height = width * 1.75
        if width < _SMALLEST_LANTERN:
            return
        for left in room.places(width):
            depth = room.depth(left, left + width, below=False)
            if depth < height * 1.15:
                continue
            string = min(depth - height, height * room.between(0.3, 1.3))
            top = room.edge[1]
            box = left, top, left + width, top + string + height
            pen = room.pen(box)
            pen.line([(left + width / 2, top), (left + width / 2, top + string)], width * 0.025, room.inks.main)
            _lantern(pen, (left, top + string, left + width, box[3]), room.inks)
            pen.lay_on(room.image)
            hung += 1
            break
        if hung == _MOST_LANTERNS:
            return


def _lantern(pen: Pen, box: Box, inks: Inks) -> None:
    left, top, right, bottom = box
    width, height, middle = right - left, bottom - top, (left + right) / 2

    def row(part: float, half: float) -> tuple[Point, Point]:
        return (middle - half * width, top + part * height), (middle + half * width, top + part * height)

    def body(shrink: float) -> list[Point]:
        sides = [row(0.27, 0.26 * shrink), row(0.45, 0.48 * shrink), row(0.6, 0.48 * shrink), row(0.8, 0.24 * shrink)]
        return [one for one, _ in sides] + [other for _, other in reversed(sides)]

    pen.disc((middle, top + 0.035 * height), 0.035 * height, inks.main)
    pen.disc((middle, top + 0.035 * height), 0.018 * height, inks.light)
    dome = [(middle, top + 0.06 * height)]
    curve = [(0.03, 0.07), (0.06, 0.11), (0.14, 0.15), (0.22, 0.19), (0.27, 0.235)]
    dome += [(middle + half * width, top + part * height) for half, part in curve]
    dome += [(middle - half * width, top + part * height) for half, part in reversed(curve)]
    pen.polygon(dome, inks.main)
    pen.block((*row(0.23, 0.31)[0], *row(0.28, 0.31)[1]), inks.strong, 0.012 * height)
    pen.polygon(body(1), inks.main)
    for shift in (-0.27, 0, 0.27):  # three windows with pointed arches
        x, half = middle + shift * width, (0.1 if shift else 0.12) * width
        low, high = (0.7, 0.42) if shift == 0 else (0.655, 0.45)
        sill, arch = top + low * height, top + high * height
        arc = [
            (x + math.cos(step / 8 * math.pi) * half, arch - math.sin(step / 8 * math.pi) * half) for step in range(9)
        ]
        arc[4] = (x, arch - 1.35 * half)
        pen.polygon([(x + half * 0.8, sill), *arc, (x - half * 0.8, sill)], inks.light)
    pen.block((*row(0.79, 0.28)[0], *row(0.84, 0.28)[1]), inks.strong, 0.012 * height)
    pen.polygon([*row(0.84, 0.18), (middle, top + 0.92 * height)], inks.main)
    pen.line([(middle, top + 0.9 * height), (middle, bottom - 0.03 * height)], 0.03 * width, inks.main)
    pen.disc((middle, bottom - 0.03 * height), 0.025 * height, inks.main)


def _garlands(room: Room) -> None:
    """Strings of small flags in bows along the upper edge, wherever it is free."""
    left, top, right, _ = room.edge
    step = (right - left) / _COLUMNS
    depths = [room.depth(left + number * step, left + (number + 1) * step, below=False) for number in range(_COLUMNS)]
    for part in (0.2, 0.15, 0.11, 0.08, 0.055, 0.035, 0.025):
        runs = _runs([depth >= room.short * part for depth in depths])
        wide = [(start, end) for start, end in runs if (end - start) * step >= room.short * max(part * 1.7, 0.18)]
        if sum(end - start for start, end in wide) >= _COLUMNS * 0.38:
            break
    for start, end in wide:
        box = left + start * step, top, left + end * step, top + room.short * part
        pen = room.pen(box)
        bows = max(round((box[2] - box[0]) / (room.short * part * room.between(3.2, 4.4))), 1)
        length = (box[2] - box[0]) / bows
        sag, first = room.between(0.34, 0.46), int(room.between(0, 2.99))
        for number in range(bows):
            _bow(
                pen,
                (box[0] + number * length, top, box[0] + (number + 1) * length, box[3]),
                sag,
                room.inks.flags(first),
            )
        pen.lay_on(room.image)


def _runs(wanted: Sequence[bool]) -> list[tuple[int, int]]:
    """Start and end of each stretch that is True."""
    runs, start = [], None
    for number, one in enumerate([*wanted, False]):
        if one and start is None:
            start = number
        elif not one and start is not None:
            runs.append((start, number))
            start = None
    return runs


def _bow(pen: Pen, box: Box, deep: float, colours: Sequence[str]) -> None:
    """One bow of flags; its middle hangs down by a part of the height of the box."""
    left, top, right, bottom = box
    sag, size = (bottom - top) * deep, (bottom - top) * 0.5

    def at(part: float) -> Point:
        return left + (right - left) * part, top + (bottom - top) * 0.03 + sag * 4 * part * (1 - part)

    flags = max(round((right - left) / (size * 0.95)), 3)
    for number in range(flags):
        start, end = at((number + 0.1) / flags), at((number + 0.9) / flags)
        tip = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2 + size
        pen.polygon([start, end, tip], colours[number % 3])
    pen.line([at(step / 40) for step in range(41)], size * 0.07, colours[-1])


# --- standing on the lower edge ---------------------------------------------------------------------------------------


def _groups(
    room: Room, parts: Sequence[float], low: float, high: float, paint: Callable[[Pen, Box, Room], None]
) -> None:
    """Up to two groups on the lower edge, as big as fits.

    Args:
        room: The canvas.
        parts: Widths that are tried, as parts of the short side.
        low: The least height, as a part of the width.
        high: The greatest height.
        paint: Draws a group in its box.
    """
    for part in parts:
        width = room.short * part
        found = [at for at in room.places(width) if room.depth(at, at + width, below=True) >= width * low]
        if not found:
            continue
        far = max(found, key=lambda at: abs(at - found[0]))
        for left in (found[0], far) if abs(far - found[0]) > room.short / 2 else found[:1]:
            height = min(room.depth(left, left + width, below=True), width * high)
            box = left, room.edge[3] - height, left + width, room.edge[3]
            pen = room.pen(box)
            paint(pen, box, room)
            pen.lay_on(room.image)
        return


def _candles(room: Room) -> None:
    """Three candles of different heights with their flames."""
    _groups(room, (0.3, 0.25, 0.2, 0.16, 0.12, 0.09, 0.06, 0.045), 0.7, 1.15, _three_candles)


def _three_candles(pen: Pen, box: Box, room: Room) -> None:
    left, top, right, bottom = box
    wide, inks = (right - left) / 3.5, room.inks
    for number, part in enumerate((room.between(0.55, 0.75), 1.0, room.between(0.4, 0.6))):
        x = left + wide * (0.1 + 1.15 * number)
        head = bottom - (bottom - top) * part
        flame, middle = min(wide * 1.1, (bottom - head) * 0.4), x + wide / 2
        wax = head + flame * 1.18
        pen.block((x, wax, x + wide, bottom + wide), inks.main, wide * 0.14)
        pen.oval((x, wax - wide * 0.14, x + wide, wax + wide * 0.16), inks.soft)
        pen.line([(middle, wax), (middle, wax - flame * 0.2)], wide * 0.07, inks.dark)
        for size, colour in ((1.0, inks.main), (0.55, inks.light)):
            pen.polygon(_drop((middle, wax - flame * 0.14), flame * size), colour)


def _drop(foot: Point, height: float) -> list[Point]:
    """A flame: round below and pointed above."""
    points = []
    for step in range(33):
        part = step / 32
        half = height * 0.34 * math.sin(math.pi * part**0.6)
        points.append((half, foot[1] - height * part))
    return [(foot[0] + half, y) for half, y in points] + [(foot[0] - half, y) for half, y in reversed(points)]


def _pencils(room: Room) -> None:
    """A row of pencils that look over the lower edge."""
    _groups(room, (0.3, 0.26, 0.22, 0.18, 0.14, 0.11, 0.08), 0.42, 1.1, _four_pencils)


def _four_pencils(pen: Pen, box: Box, room: Room) -> None:
    left, top, right, bottom = box
    wide, inks = (right - left) / 4.45, room.inks
    tip, room_to_move = wide * 1.25, max(bottom - top - wide * 1.7, 0)
    tallest = round(room.between(1, 2))
    for number in range(4):
        x = left + number * wide * 1.15
        head = top + (0 if number == tallest else room_to_move * room.between(0.15, 0.9))
        body, lead = (inks.main, inks.soft)[number % 2], head + tip * 0.32
        pen.block((x, head + tip, x + wide, bottom + wide), body)
        pen.block((x + wide * 0.64, head + tip, x + wide, bottom + wide), _mixed(body, inks.dark, 0.3))
        pen.polygon([(x + wide / 2, head), (x + wide, head + tip), (x, head + tip)], inks.light)
        for third in range(3):  # the wavy end of the paint
            pen.disc((x + wide * (third + 0.5) / 3, head + tip), wide / 6, inks.light)
        half = wide / 2 * 0.32
        pen.polygon([(x + wide / 2, head), (x + wide / 2 + half, lead), (x + wide / 2 - half, lead)], inks.dark)


# --- growing and floating ---------------------------------------------------------------------------------------------


def _moon(room: Room) -> None:
    """A thin crescent, high up and rather on the right; none when only the lower half has room."""
    left, top, right, bottom = room.edge
    for part in (0.22, 0.18, 0.15, 0.12, 0.1, 0.08, 0.06, 0.045):
        size = room.short * part
        free = []
        for across in range(25):
            for down in range(25):
                x = left + room.air + (right - left - 2 * room.air - size) * across / 24
                y = top + room.air + (bottom - top - 2 * room.air - size) * down / 24
                if y + size / 2 < (top + bottom) / 2 and room.is_free((x, y, x + size, y + size)):
                    free.append((down / 24 - across / 48 + room.between(0, 0.35), x, y))
        if free:
            _, x, y = min(free)
            pen = room.pen((x, y, x + size, y + size))
            pen.polygon(_crescent((x + size / 2, y + size / 2), size / 2), room.inks.main)
            pen.lay_on(room.image)
            return


def _crescent(centre: Point, radius: float) -> list[Point]:
    """A crescent that opens to the upper right: the outer arc, and back along a smaller circle."""
    turn, shift, inner = -math.pi / 5, radius * 0.36, radius * 0.8
    # Where the two circles meet, as an angle from the line between their centres.
    outer_half = math.acos((radius**2 + shift**2 - inner**2) / (2 * radius * shift))
    inner_half = math.acos((radius**2 - shift**2 - inner**2) / (2 * inner * shift))
    other = _from(centre, turn, shift)
    steps = 64
    out = [
        _from(centre, turn + outer_half + (_TURN - 2 * outer_half) * step / steps, radius) for step in range(steps + 1)
    ]
    back = [
        _from(other, turn - inner_half - (_TURN - 2 * inner_half) * step / steps, inner) for step in range(steps + 1)
    ]
    return out + back


def _leaves(room: Room) -> None:
    """Two twigs that grow out of corners or close to them, where there is the most room."""
    for _ in range(2):
        found = [box for corner in range(4) for box in _corner_boxes(room, corner, (0, 0))]
        if not found:  # the corners can have a decoration of their own
            beside = (_BESIDE, 0), (0, _BESIDE)
            found = [box for corner in range(4) for off in beside for box in _corner_boxes(room, corner, off)]
        if not found:
            return
        box, start = max(found, key=lambda one: _worth(one[0], room) * room.between(0.8, 1))
        pen = room.pen(box)
        _twig(pen, box, start, room)
        pen.lay_on(room.image)


def _worth(box: Box, room: Room) -> float:
    """How good a box is for a twig: big, and not too thin."""
    width, height = box[2] - box[0], box[3] - box[1]
    return min(width, height) * math.sqrt(width * height) / room.short**2


def _corner_boxes(room: Room, corner: int, beside: Point) -> Iterator[tuple[Box, Point]]:
    """The free boxes in a corner, or moved off it by parts of the short side, each with its point next to it."""
    left, top, right, bottom = room.edge
    off_x, off_y = beside[0] * room.short, beside[1] * room.short
    x, y = (right - off_x if corner % 2 else left + off_x), (bottom - off_y if corner > 1 else top + off_y)
    lengths = [room.short * part for part in (0.05, 0.07, 0.09, 0.12, 0.16, 0.2, 0.26, 0.34, 0.45, 0.6, 0.75)]
    for width in lengths:
        for height in lengths:
            if max(width, height) > 6 * min(width, height):
                continue
            box = (
                x - width if corner % 2 else x,
                y - height if corner > 1 else y,
                x if corner % 2 else x + width,
                y if corner > 1 else y + height,
            )
            if room.is_free(box):
                yield box, (x, y)


def _twig(pen: Pen, box: Box, corner: Point, room: Room) -> None:
    """A bent twig from the corner to the far end of its box, with leaves in pairs that get smaller."""
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    thin, long = min(width, height), max(width, height)
    even = thin / long  # 1 for a square, where the twig runs from corner to corner
    far = (right if corner[0] == left else left), (bottom if corner[1] == top else top)
    start, end = list(corner), list(far)
    across = 0 if width < height else 1  # the axis of the short side
    middle = (corner[across] + far[across]) / 2
    for point, pull in ((start, 1 - even), (end, 1 - even * 0.7)):
        point[across] += (middle - point[across]) * pull
    length = thin * (0.62 if even < 1 / 2 else 0.5)
    pairs = max(round(long * 1.1 / length) + 1, 3)
    bend = thin * room.between(-0.07, 0.07)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    reach = math.hypot(end[0] - start[0], end[1] - start[1])

    def at(part: float) -> Point:
        on_line = _from((start[0], start[1]), angle, reach * part * 0.99)
        return _from(on_line, angle + math.pi / 2, bend * math.sin(math.pi * part))

    last = 1 - length * 0.8 / reach
    pen.line([at(last * step / 30) for step in range(31)], max(thin * 0.022, 2), room.inks.strong)
    for number in range(pairs):
        part = last * (number + 0.35) / pairs
        size = length * (1 - 0.3 * number / pairs)
        for side in (-1, 1):
            base = at(part + (0.25 * last / pairs if side > 0 else 0))
            lean = angle + side * room.between(0.6, 0.85)
            colour = room.inks.main if (number + (side > 0)) % 3 else room.inks.soft
            _leaf(pen, base, lean, _fitting(box, base, lean, size), (colour, room.inks.strong))
    _leaf(pen, at(last), angle, _fitting(box, at(last), angle, length * 0.8), (room.inks.main, room.inks.strong))


def _fitting(box: Box, base: Point, angle: float, length: float) -> float:
    """The length, or less when the leaf would leave the box."""
    while length > 1:
        if all(box[0] <= x <= box[2] and box[1] <= y <= box[3] for x, y in _blade(base, angle, length)):
            return length
        length *= 0.93
    return length


def _blade(base: Point, angle: float, length: float) -> list[Point]:
    """The outline of a leaf: widest near its stem, pointed at its tip."""
    sides: tuple[list[Point], list[Point]] = ([], [])
    for step in range(21):
        part = step / 20
        half = length * 0.2 * math.sin(math.pi * part**0.8) ** 0.9 if 0 < part < 1 else 0
        on_rib = _from(base, angle, length * part)
        for side, turn in zip(sides, (1, -1), strict=True):
            side.append(_from(on_rib, angle + turn * math.pi / 2, half))
    return sides[0] + sides[1][::-1]


def _leaf(pen: Pen, base: Point, angle: float, length: float, colours: tuple[str, str]) -> None:
    colour, rib = colours
    pen.polygon(_blade(base, angle, length), colour)
    pen.line([base, _from(base, angle, length * 0.8)], max(length * 0.022, 1), rib)


def _flowers(room: Room) -> None:
    """Up to seven flowers that look over the edges."""
    left, top, right, bottom = room.edge
    drawn = 0
    for part in (0.19, 0.16, 0.13, 0.1, 0.1, 0.08, 0.08, 0.06, 0.06, 0.045, 0.035, 0.027):
        radius = room.short * part
        spots = [(x, y) for x in (left, right) for y in (top, bottom)]
        for _ in range(_COLUMNS):
            along, side = next(room.chance), next(room.chance) < (right - left) / (right - left + bottom - top)
            near = next(room.chance) < 1 / 2
            if side:
                spots.append((left + (right - left) * along, top if near else bottom))
            else:
                spots.append((left if near else right, top + (bottom - top) * along))
        for x, y in spots:
            box = x - radius, y - radius, x + radius, y + radius
            if room.is_free(box):
                pen = room.pen(box)
                _flower(pen, (x, y), radius, room)
                pen.lay_on(room.image)
                drawn += 1
                break
        if drawn == _MOST_FLOWERS:
            return


def _flower(pen: Pen, centre: Point, radius: float, room: Room) -> None:
    """Two rings of round petals and a heart."""
    inks, turn = room.inks, room.between(0, 1)
    rings = ((9, 1.0, 0.25, inks.main), (7, 0.66, 0.2, inks.soft))
    for petals, reach, half, colour in rings:
        for number in range(petals):
            angle = turn + _TURN * number / petals
            pen.polygon(_petal(centre, angle, radius * reach, radius * half), colour)
            if reach == 1:
                start, end = _from(centre, angle, radius * 0.5), _from(centre, angle, radius * 0.86)
                pen.line([start, end], max(radius * 0.02, 1), inks.strong)
        turn += math.pi / petals
    pen.disc(centre, radius * 0.24, inks.strong)
    for number in range(8):
        pen.disc(_from(centre, turn + _TURN * number / 8, radius * 0.15), radius * 0.035, inks.light)


def _petal(centre: Point, angle: float, length: float, half: float) -> list[Point]:
    """A petal, broad and round at its end: halves of two ellipses that meet where it is widest."""
    points = []
    for step in range(49):
        turn = math.pi * step / 24
        along, aside = math.cos(turn), math.sin(turn)
        on_rib = _from(centre, angle, length * (_WIDEST + along * (1 - _WIDEST if along > 0 else _WIDEST)))
        points.append(_from(on_rib, angle + math.pi / 2, half * aside))
    return points


def _confetti(room: Room) -> None:
    """Small discs, strips and triangles, more of them above than below."""
    left, top, right, bottom = room.edge
    colours = room.inks.main, room.inks.soft, room.inks.strong
    for number in range(150):
        size = room.short * room.between(0.009, 0.021)
        x = left + size + (right - left - 2 * size) * next(room.chance)
        y = top + size + (bottom - top - 2 * size) * (next(room.chance) + next(room.chance) / 255) ** 1.4 / 1.01
        box = x - size, y - size, x + size, y + size
        angle = room.between(0, _TURN)
        if not room.is_free(box):
            continue
        pen, colour = room.pen(box), colours[number % 3]
        if number % 4 == 0:
            pen.disc((x, y), size * 0.62, colour)
        elif number % 4 == 1:
            pen.polygon([_from((x, y), angle + _TURN * third / 3, size * 0.85) for third in range(3)], colour)
        else:
            turns = 0.4, math.pi - 0.4, math.pi + 0.4, -0.4
            pen.polygon([_from((x, y), angle + turn, size * 0.95) for turn in turns], colour)
        pen.lay_on(room.image)


_DRAWN: dict[Shape, Callable[[Room], None]] = {
    Shape.LANTERNS: _lanterns,
    Shape.MOON: _moon,
    Shape.GARLANDS: _garlands,
    Shape.LEAVES: _leaves,
    Shape.FLOWERS: _flowers,
    Shape.CONFETTI: _confetti,
    Shape.CANDLES: _candles,
    Shape.PENCILS: _pencils,
}
