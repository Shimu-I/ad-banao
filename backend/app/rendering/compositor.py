"""Draws an ad in one of the playbook's arrangements: each piece in its slot, with the colours and fonts of a design.

app.rendering.render draws the older ads, which have one arrangement and a colour template. Both share the page, the
seller's own placement and the text fitting.

Words get a scrim, a soft patch of the ad's own colour behind them, wherever the backdrop leaves less contrast than
READABLE. It is measured on the pixels, so it also works for a painted background and for colours the seller chose.
"""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFilter

from app.ai.playbook.model import Align, Archetype, Decoration, FontChoice, Slot, TypePair
from app.domain.catalog import AdSize
from app.domain.palette import Palette, contrast
from app.rendering.cutout import cut_out
from app.rendering.fitting import SHRINK_STEP, TextStyle, fit
from app.rendering.fonts import TextFont, text_font
from app.rendering.layout import apply_layout
from app.rendering.render import SCALE, Box, Page
from app.rendering.result import RenderResult
from app.rendering.scene import SIZES, AdScene

READABLE = 4.5
"""The lowest contrast of words with what is behind them (WCAG 2.2, normal text)."""
OPACITIES = (0.6, 0.75, 0.9, 1.0)
"""How much a scrim covers; the first that makes the words readable is used."""

_LEADING = 1.2  # the playbook's boxes have room for lines of this height
_STRONG = 700
_CELL = 16 * SCALE  # pixels: the backdrop is measured in squares of about the size of a letter
_SCRIM_BLUR = 6 * SCALE
_SHADOW_WIDTH, _SHADOW_HEIGHT = 0.86, 0.024  # of the product's width, and of the picture's
_SHADOW_STRENGTH = 110  # of 255
_SMALLEST_PRICE = 4  # pixels: a price only ever gets smaller, it is never shortened


@dataclass(frozen=True)
class Design:
    """The choices an ad is drawn with.

    Attributes:
        archetype: The arrangement, with a layout for every size.
        type_pair: The fonts.
        palette: The colours by what they are for.
        shown: The slots that are used; the others stay empty.
    """

    archetype: Archetype
    type_pair: TypePair
    palette: Palette
    shown: frozenset[Slot]


@dataclass
class DesignedScene(AdScene):
    """An ad with a design. Its colour template is not used.

    Attributes:
        design: The choices.
        badge: The words of the corner mark; empty for none.
        contact: How to reach the seller; empty for none.
    """

    design: Design = field(kw_only=True)
    badge: str = ""
    contact: str = ""


@dataclass(frozen=True)
class Line:
    """Words in one font on the canvas: where they start, and the height of their middle."""

    text: str
    font: TextFont
    x: float
    middle: float
    ink: str
    struck: bool = False


@dataclass(frozen=True)
class Piece:
    """A piece with words, placed but not drawn.

    Attributes:
        lines: Its words.
        box: The space they take, or that of the shape behind them.
        fill: The colour of that shape; None when the words stand on the backdrop.
    """

    lines: tuple[Line, ...]
    box: Box
    fill: str | None = None


def render_design(scene: DesignedScene, max_side: int | None = None) -> RenderResult:
    """Draw the ad; with max_side as a smaller picture of the same thing, as app.rendering.render.render() does."""
    page = compose(scene)
    return RenderResult(page.png(max_side), tuple(page.warnings))


def compose(scene: DesignedScene) -> "DesignedPage":
    """The drawn page, with what was placed on it."""
    page = DesignedPage.begin(scene)
    page.paste_background()
    page.draw_decoration()
    page.draw_product()
    page.place_words()
    page.draw_scrims()
    page.draw_mark()
    page.draw_words()
    return page


@dataclass
class DesignedPage(Page):
    """One designed ad while it is drawn.

    Attributes:
        design: The choices.
        words: The pieces with words, by slot.
        extra_words: The texts the seller added.
        scrims: The slots that needed one.
    """

    design: Design = field(kw_only=True)
    words: dict[Slot, Piece] = field(default_factory=dict)
    extra_words: list[Piece] = field(default_factory=list)
    scrims: list[Slot] = field(default_factory=list)

    @classmethod
    def begin(cls, scene: DesignedScene) -> "DesignedPage":
        """An empty page with the slots of the ad's size and the seller's changes to them."""
        design = scene.design
        slots = design.archetype.layouts[AdSize(scene.size)]
        places = {slot.value: (box.x, box.y, box.w, box.h) for slot, box in slots.items()}
        sizes = {slot.value: box.font_size for slot, box in slots.items() if box.font_size is not None}
        layout, font_pct, changes = apply_layout(places, sizes, scene.layout)
        for slot, size in sizes.items():
            layout[slot][3] *= font_pct[slot] / size  # bigger letters need a higher place, else they shrink back
        changes.hidden |= {slot.value for slot in Slot if slot not in design.shown}
        width, height, _ = SIZES[scene.size]
        image = Image.new("RGB", (width * SCALE, height * SCALE), changes.bg_color or design.palette.background)
        return cls(scene, image, ImageDraw.Draw(image), layout, font_pct, changes, [], design=design)

    def slot_box(self, slot: Slot) -> Box:
        """A slot on the canvas; one that the seller moved over the edge is pushed back inside."""
        x, y, w, h = self.layout[slot]
        width, height = w / 100 * self.width, h / 100 * self.height
        left = max(min(x / 100 * self.width, self.width - width), 0)
        top = max(min(y / 100 * self.height, self.height - height), 0)
        return left, top, left + width, top + height

    # --- the product and what is around it -------------------------------------------------------------------------

    def draw_product(self) -> None:
        """The photo in its box, or a cutout standing in it; under one that stands free lies a shadow."""
        if not self.shown(Slot.PHOTO):
            return
        left, top, width, height = self.photo_box()
        picture = self.photo_or_stand_in(width, height)
        if picture.mode == "RGBA":  # a cutout
            if seen := picture.getchannel("A").getbbox():
                self.draw_shadow(left + seen[0], left + seen[2], top + seen[3])
            self.image.paste(picture, (left, top), picture)
            return
        if left > 0 and top > 0 and left + width < self.width and top + height < self.height:
            self.draw_shadow(left, left + width, top + height)
        self.image.paste(picture, (left, top))

    def displayed_photo(self, data: bytes, width: int, height: int) -> Image.Image:
        """The product standing in the box when its surroundings are clear, else the cropped photo."""
        return cut_out(data, width, height, self.changes.photo_focus) or super().displayed_photo(data, width, height)

    def draw_shadow(self, left: float, right: float, ground: float) -> None:
        """A soft dark ellipse where the product touches the ground."""
        half_width, half_height = (right - left) * _SHADOW_WIDTH / 2, self.width * _SHADOW_HEIGHT / 2
        middle, blur = (left + right) / 2, half_height / 3
        mask = Image.new("L", self.image.size)
        ellipse = (middle - half_width, ground - half_height, middle + half_width, ground + half_height)
        ImageDraw.Draw(mask).ellipse(ellipse, fill=_SHADOW_STRENGTH)
        self.paste_soft("#000000", mask, ellipse, blur)

    def paste_soft(self, colour: str, mask: Image.Image, box: Box, blur: float) -> None:
        """Paint a colour through a mask with blurred edges; only the part around the box is worked on."""
        reach = 3 * blur
        left, top = max(math.floor(box[0] - reach), 0), max(math.floor(box[1] - reach), 0)
        right, bottom = min(math.ceil(box[2] + reach), self.width), min(math.ceil(box[3] + reach), self.height)
        if left < right and top < bottom:
            soft = mask.crop((left, top, right, bottom)).filter(ImageFilter.GaussianBlur(blur))
            self.image.paste(colour, (left, top, right, bottom), soft)

    def draw_decoration(self) -> None:
        """The frame of the arrangement, in the space that its layouts leave at the edges."""
        decoration = self.design.archetype.decoration
        if decoration == Decoration.NONE:
            return
        short, colour = min(self.image.size), self.design.palette.accent
        line = max(round(short * 0.004), SCALE)
        self.frame(short * 0.032, line, colour)
        if decoration == Decoration.FESTIVAL_FRAME:
            self.frame(short * 0.032 + 3 * line, max(line // 2, 1), colour)
            self.draw_corners(short, colour)

    def frame(self, inset: float, line: int, colour: str) -> None:
        """A line around the ad."""
        self.draw.rectangle((inset, inset, self.width - inset, self.height - inset), outline=colour, width=line)

    def draw_corners(self, short: int, colour: str) -> None:
        """A quarter of a flower in each corner: rings in turn in the accent and the ground."""
        ground = self.changes.bg_color or self.design.palette.background
        for x in (0, self.width):
            for y in (0, self.height):
                for part, fill in ((0.085, colour), (0.07, ground), (0.06, colour), (0.028, ground)):
                    radius = short * part
                    self.draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill)

    def draw_mark(self) -> None:
        """The brand's logo, as big as its slot allows."""
        mark = self.read_logo()
        if mark is None:
            return
        left, top, right, bottom = self.slot_box(Slot.LOGO)
        ratio = min((right - left) / mark.width, (bottom - top) / mark.height)
        size = max(round(mark.width * ratio), 1), max(round(mark.height * ratio), 1)
        mark = mark.resize(size, Image.Resampling.LANCZOS)
        self.image.paste(mark, (round(self.start_of(size[0], left, right)), round(top)), mark)

    # --- placing the words -----------------------------------------------------------------------------------------

    def place_words(self) -> None:
        """Decide where every piece with words goes, how big it is and in which colour."""
        scene, pair, palette = self.scene, self.design.type_pair, self.design.palette
        if not isinstance(scene, DesignedScene):
            raise TypeError("a designed page needs a designed scene")
        strong = pair.body.model_copy(update={"weight": _STRONG})
        placed = {
            Slot.HEADLINE: self.block(Slot.HEADLINE, scene.headline, pair.headline),
            Slot.TAGLINE: self.block(Slot.TAGLINE, scene.tagline, pair.body),
            Slot.CONTACT: self.block(Slot.CONTACT, scene.contact, pair.body),
            Slot.BADGE: self.pill(Slot.BADGE, scene.badge, strong),
            Slot.BUTTON: self.pill(Slot.BUTTON, scene.cta, strong),
            Slot.PRICE: self.price(pair),
        }
        self.words = {slot: piece for slot, piece in placed.items() if piece is not None}
        for extra in self.changes.extras:
            left, top = extra["x"] / 100 * self.width, extra["y"] / 100 * self.height
            box = left, top, left + extra["w"] / 100 * self.width, self.height * 0.97
            size = round(extra["fs"] / 100 * self.width)
            self.extra_words.append(
                self.lines_in(
                    box, extra["text"], _style(size, pair.body), extra["color"] or palette.text, centred=False
                )
            )

    def block(self, slot: Slot, text: str, font: FontChoice) -> Piece | None:
        """Words on the backdrop, wrapped and fitted into their slot; None when there are none to show."""
        if not text.strip() or not self.shown(slot):
            return None
        ink = self.changes.colors.get(slot, self.design.palette.text)
        return self.lines_in(self.slot_box(slot), text, _style(self.font_size(slot), font), ink, centred=self.centred)

    def lines_in(self, box: Box, text: str, style: TextStyle, ink: str, *, centred: bool) -> Piece:
        """The text from the top of a box, a little lower when its marks would reach out of it and there is room."""
        left, top, right, bottom = box
        used, texts, height = fit(text, style, right - left, bottom - top)
        over = used.rise(texts[0]) - used.below_middle - height / 2
        top += min(max(over, 0), max(bottom - top - len(texts) * height, 0))
        lines = tuple(
            Line(
                line,
                used,
                left + (right - left - used.getlength(line)) / 2 if centred else left,
                top + (number + 0.5) * height,
                ink,
            )
            for number, line in enumerate(texts)
        )
        return _piece(lines, top, top + len(lines) * height)

    def pill(self, slot: Slot, text: str, font: FontChoice) -> Piece | None:
        """One line on a rounded shape: the button and the badge."""
        if not text.strip() or not self.shown(slot):
            return None
        left, top, right, bottom = self.slot_box(slot)
        em = self.font_size(slot)
        room = right - left - 1.6 * em
        used, texts, _ = fit(text, _style(em, font), room, em * _LEADING)
        length = used.getlength(texts[0])
        height = min(max(bottom - top, em * 1.5), em * 2.2)
        start = self.start_of(length + 1.6 * em, left, right)
        middle = (top + bottom) / 2
        ink = self.changes.colors.get(slot, self.design.palette.on_accent)
        line = Line(texts[0], used, start + 0.8 * em, middle, ink)
        box = start, middle - height / 2, start + length + 1.6 * em, middle + height / 2
        return Piece((line,), box, self.changes.fills.get(slot, self.design.palette.accent))

    def price(self, pair: TypePair) -> Piece | None:
        """The old price struck through, the price and the unit in one line; it shrinks until all of it fits."""
        if not self.shown(Slot.PRICE):
            return None
        left, top, right, bottom = self.slot_box(Slot.PRICE)
        scene = self.scene
        # Text, size as a part of the price's, weight, font, struck through.
        parts = [
            (scene.original_price.strip(), 0.6, pair.body.weight, pair.body.bangla, True),
            (scene.price.strip(), 1.0, _STRONG, pair.headline.bangla, False),
            (scene.unit.strip(), 0.6, pair.body.weight, pair.body.bangla, False),
        ]
        parts = [part for part in parts if part[0]]
        em = float(self.font_size(Slot.PRICE))
        while True:
            fonts = [text_font(round(em * size), weight, bangla) for _, size, weight, bangla, _ in parts]
            lengths = [font.getlength(part[0]) for font, part in zip(fonts, parts, strict=True)]
            total = sum(lengths) + 0.35 * em * (len(parts) - 1)
            if total <= right - left or em <= _SMALLEST_PRICE:
                break
            em *= SHRINK_STEP
        x, middle, ink = self.start_of(total, left, right), (top + bottom) / 2, self.price_ink()
        lines = []
        for font, length, (text, _, _, _, struck) in zip(fonts, lengths, parts, strict=True):
            lines.append(Line(text, font, x, middle, ink, struck))
            x += length + 0.35 * em
        fill = self.changes.fills.get(Slot.PRICE)
        return _piece(tuple(lines), middle - em * _LEADING / 2, middle + em * _LEADING / 2, fill)

    def price_ink(self) -> str:
        """The accent where it can be read as well as the text, else the text's colour."""
        palette = self.design.palette
        clear = min(contrast(palette.accent, ground) for ground in (palette.background, palette.surface)) >= READABLE
        return self.changes.colors.get(Slot.PRICE, palette.accent if clear else palette.text)

    @property
    def centred(self) -> bool:
        """Whether the arrangement centres its pieces."""
        return self.design.archetype.align == Align.CENTER

    def start_of(self, length: float, left: float, right: float) -> float:
        """Where something of this length begins between two edges."""
        return left + (right - left - length) / 2 if self.centred else left

    # --- making the words readable ---------------------------------------------------------------------------------

    def draw_scrims(self) -> None:
        """Put a soft patch behind each text whose backdrop is too close to its colour, unless the seller wants none."""
        if not self.changes.panel:
            return
        patches: dict[tuple[str, float], list[Box]] = {}
        texts: list[tuple[Slot | None, Piece]] = [*self.words.items(), *((None, piece) for piece in self.extra_words)]
        for slot, piece in texts:
            if piece.fill is not None or not piece.lines:
                continue
            ink, cells = piece.lines[0].ink, self.backdrop(piece.box)
            if _lowest(cells, ink) >= READABLE:
                continue
            colour = self.scrim_colour(ink)
            enough = (part for part in OPACITIES if _lowest(_mixed(cells, colour, part), ink) >= READABLE)
            patches.setdefault((colour, next(enough, OPACITIES[-1])), []).append(piece.box)
            if slot is not None:
                self.scrims.append(slot)
        for (colour, opacity), boxes in patches.items():
            self.draw_patch(colour, opacity, boxes)

    def backdrop(self, box: Box) -> set[tuple[int, int, int]]:
        """The colours behind a box, one for each square of about a letter's size."""
        left, top = max(math.floor(box[0]), 0), max(math.floor(box[1]), 0)
        right, bottom = min(math.ceil(box[2]), self.width), min(math.ceil(box[3]), self.height)
        if left >= right or top >= bottom:
            return set()
        grid = max(round((right - left) / _CELL), 1), max(round((bottom - top) / _CELL), 1)
        small = self.image.resize(grid, Image.Resampling.BOX, box=(left, top, right, bottom))
        found = small.getcolors(grid[0] * grid[1]) or []
        return {(colour[0], colour[1], colour[2]) for _, colour in found if isinstance(colour, tuple)}

    def scrim_colour(self, ink: str) -> str:
        """The ad's surface; for a colour of the seller's that cannot be read on it, black or white."""
        surface = self.design.palette.surface
        if contrast(ink, surface) >= READABLE:
            return surface
        return max("#000000", "#ffffff", key=lambda colour: contrast(ink, colour))

    def draw_patch(self, colour: str, opacity: float, boxes: Iterable[Box]) -> None:
        """One patch for all the boxes, so that neighbours flow together. It spares the photo when no box is on it."""
        boxes = list(boxes)
        pad = 2.5 * _SCRIM_BLUR
        mask = Image.new("L", self.image.size)
        pen = ImageDraw.Draw(mask)
        for left, top, right, bottom in boxes:
            pen.rounded_rectangle((left - pad, top - pad, right + pad, bottom + pad), pad, fill=round(255 * opacity))
        mask = mask.filter(ImageFilter.GaussianBlur(_SCRIM_BLUR))
        if self.shown(Slot.PHOTO):
            left, top, width, height = self.photo_box()
            photo = left, top, left + width, top + height
            if not any(_meet(box, photo) for box in boxes):
                mask.paste(0, photo)
        self.image.paste(colour, (0, 0), mask)

    # --- drawing the words -----------------------------------------------------------------------------------------

    def draw_words(self) -> None:
        """Draw every placed piece, the shape behind it first."""
        for piece in [*self.words.values(), *self.extra_words]:
            if piece.fill is not None:
                self.draw.rounded_rectangle(piece.box, radius=(piece.box[3] - piece.box[1]) * 0.28, fill=piece.fill)
            for line in piece.lines:
                line.font.draw_centred(self.draw, (line.x, line.middle), line.text, line.ink)
                if line.struck:
                    end = line.x + line.font.getlength(line.text)
                    thick = max(line.font.size // 12, 2)
                    self.draw.line((line.x, line.middle, end, line.middle), fill=line.ink, width=thick)


def _style(px: int, font: FontChoice) -> TextStyle:
    return TextStyle(px, font.weight, _LEADING, font.bangla)


def _piece(lines: Sequence[Line], top: float, bottom: float, fill: str | None = None) -> Piece:
    left = min(line.x for line in lines)
    right = max(line.x + line.font.getlength(line.text) for line in lines)
    return Piece(tuple(lines), (left, top, right, bottom), fill)


def _lowest(cells: Iterable[tuple[int, int, int]], ink: str) -> float:
    return min((contrast("#{:02x}{:02x}{:02x}".format(*cell), ink) for cell in cells), default=math.inf)


def _mixed(cells: Iterable[tuple[int, int, int]], colour: str, share: float) -> list[tuple[int, int, int]]:
    """The cells with a colour laid over them."""
    over = [int(colour[start : start + 2], 16) for start in (1, 3, 5)]
    mixed = []
    for cell in cells:
        red, green, blue = (round(under + (top - under) * share) for under, top in zip(cell, over, strict=True))
        mixed.append((red, green, blue))
    return mixed


def _meet(one: Box, other: Box) -> bool:
    return one[0] < other[2] and one[2] > other[0] and one[1] < other[3] and one[3] > other[1]
