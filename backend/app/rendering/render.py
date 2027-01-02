"""Draws an AdScene as a PNG with Pillow.

The picture is drawn at twice the size and scaled down, which keeps the edges of shapes smooth. The user's
photo is only cropped to fit its box here; the original bytes are never changed. Text that is too long for
its space is made smaller, and shortened with "..." only as a last resort, so nothing runs off the picture.

A photo, background or logo that cannot be read does not stop the ad: it is left out (the photo gets a drawn stand-in)
and named in the result's warnings. Any other fault is raised.
"""

import io
import logging
import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import cast

from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageStat, features

from app.ai.playbook.loader import load_playbook
from app.domain.catalog import AdSize
from app.domain.palette import contrast
from app.domain.readability import Area, MeasuredAd, TextSpot
from app.rendering import fitting
from app.rendering.cutout import SHOWN_PART, cut_out
from app.rendering.fonts import TextFont, text_font
from app.rendering.layout import ExtraText, Overrides, apply_layout
from app.rendering.product_pixels import Placement, placed
from app.rendering.result import RenderResult, RenderWarning, WarningCode
from app.rendering.scene import FONT_PCT, LAYOUTS, SIZES, TEMPLATES, AdScene

SCALE = 2
MIN_SHRINK = fitting.MIN_SHRINK
PREVIEW_MAX_SIDE = 600  # pixels: sharp enough to edit on, and a tenth of the bytes of the finished picture
_CELL = 16 * SCALE  # pixels: what is behind words is measured in squares of about the size of a letter
_BOLD = 700
_WHOLE = 100  # percent
_PROBE_SIDE = 64  # pixels: large enough to decode the whole file, small enough to be quick
_PLAIN_INKS = ("#ffffff", "#000000")
_FULL_WIDTH = 100  # percent: a photo this wide leaves no room beside it for the panel
_AIR = 0.08  # of the photo's box: a cutout without a frame of its own keeps this far from the box's edges
_SHADOW_WIDTH, _SHADOW_HEIGHT = 0.86, 0.024  # of the product's width, and of the picture's
_SHADOW_STRENGTH = 110  # of 255
_MESSAGES = {
    WarningCode.BACKGROUND_UNREADABLE: "The background could not be read, so the plain colour is shown.",
    WarningCode.PHOTO_UNREADABLE: "The product photo could not be read, so a drawing is shown in its place.",
    WarningCode.LOGO_UNREADABLE: "The logo could not be read, so it was left out.",
}

log = logging.getLogger(__name__)

Box = tuple[float, float, float, float]
"""Left, top, right and bottom, in pixels of the big canvas."""


def shapes_complex_text() -> bool:
    """Whether Pillow can use Raqm, without which Bangla letters are not joined correctly."""
    return bool(features.check("raqm"))


def _fit(
    text: str, px: int, weight: int, width: float, height: float, leading: float
) -> tuple[TextFont, list[str], float]:
    """fitting.fit() with plain values."""
    return fitting.fit(text, fitting.TextStyle(px, weight, leading), width, height)


def _focus_offset(img: Image.Image, excess: int, horizontal: bool) -> int:
    """Where to cut when the photo is larger than its box: keep the busiest part (the product or the person).

    A plain studio background has few edges, so the strip with the most edges is where the subject is. A small
    pull towards the middle stops odd picks on very flat photos.
    """
    if excess <= 0:
        return 0
    small = ImageOps.grayscale(img).resize((64, 64)).filter(ImageFilter.FIND_EDGES)
    px = cast("list[int]", list(small.get_flattened_data()))  # one channel: one int per pixel
    cells = 64
    profile = []
    for i in range(cells):
        if horizontal:
            profile.append(sum(px[r * 64 + i] for r in range(64)))
        else:
            profile.append(sum(px[i * 64 + c] for c in range(64)))
    total_len = img.width if horizontal else img.height
    window = max(round((total_len - excess) / total_len * cells), 1)
    best, best_score = 0, -1.0
    for start in range(0, cells - window + 1):
        score = float(sum(profile[start : start + window]))
        middle = abs((start + window / 2) - cells / 2) / (cells / 2)
        score *= 1 - 0.08 * middle
        if score > best_score:
            best, best_score = start, score
    return min(round(best / (cells - window) * excess) if cells > window else 0, excess)


def _cover(photo: bytes, box_w: int, box_h: int, focus: tuple[float, float, float] | None = None) -> Image.Image:
    """Scale to fill the box and crop, keeping the busiest part. This is the displayed copy, not the stored original."""
    with Image.open(io.BytesIO(photo)) as src:
        # A big photo is decoded at a smaller size first (JPEG can do this cheaply). This keeps a 16 megapixel
        # photo from taking seconds and hundreds of MB on a small server; the result is the same size on screen.
        w0, h0 = src.size
        if (src.getexif().get(274) or 1) in (5, 6, 7, 8):
            w0, h0 = h0, w0
        want = max(box_w / w0, box_h / h0) * (focus[2] if focus else 1.0)
        if want < 1:
            src.draft("RGB", (max(round(src.size[0] * want), 1), max(round(src.size[1] * want), 1)))
        img = ImageOps.exif_transpose(src).convert("RGB")
    ratio = max(box_w / img.width, box_h / img.height) * (focus[2] if focus else 1.0)
    img = img.resize(
        (max(round(img.width * ratio), 1), max(round(img.height * ratio), 1)),
        Image.Resampling.LANCZOS,
        reducing_gap=3.0,
    )
    if focus:  # the user chose which part shows: the same maths as the editor (object-position)
        left = round((img.width - box_w) * focus[0] / 100)
        top = round((img.height - box_h) * focus[1] / 100)
    else:
        horizontal = img.width > box_w
        left = _focus_offset(img, img.width - box_w, True) if horizontal else 0
        top = 0 if horizontal else _focus_offset(img, img.height - box_h, False)
    shown = img.crop((left, top, left + box_w, top + box_h))
    across, down = img.size
    shown.info[SHOWN_PART] = left / across, top / down, (left + box_w) / across, (top + box_h) / down
    return shown


def _placeholder(box_w: int, box_h: int) -> Image.Image:
    img = Image.new("RGB", (box_w, box_h), "#e9dfc4")
    d = ImageDraw.Draw(img)
    d.rectangle((0, round(box_h * 0.68), box_w, box_h), fill="#cdb98a")
    bw, bh = round(box_w * 0.2), round(box_h * 0.5)
    x, y = (box_w - bw) // 2, round(box_h * 0.68) - bh
    d.rounded_rectangle((x, y, x + bw, y + bh), radius=bw // 6, fill="#c8821c")
    d.rounded_rectangle((x + bw // 4, y - bh // 6, x + bw * 3 // 4, y + 2), radius=bw // 12, fill="#8a5a14")
    return img


def _logo(data: bytes) -> Image.Image:
    with Image.open(io.BytesIO(data)) as src:
        return src.convert("RGBA")


def can_read_photo(photo: bytes) -> bool:
    """Whether render() can draw this photo; it decodes the photo the same way, onto a tiny box.

    Running out of memory is raised: it says nothing about the photo.
    """
    try:
        _cover(photo, _PROBE_SIDE, _PROBE_SIDE)
    except MemoryError:
        raise
    except Exception as exc:
        log.warning("photo check: unreadable (%s)", type(exc).__name__, exc_info=True)
        return False
    return True


def render(scene: AdScene, max_side: int | None = None) -> RenderResult:
    """Draw the scene; the photo bytes are only cropped, never changed.

    With max_side the picture comes out smaller, for a preview. It is drawn exactly like the finished one and only
    scaled down further at the end: on a smaller canvas the words would wrap and shrink differently.

    Several pictures at once can use up a small server's memory: the caller decides how many run (see AdService).
    """
    page = Page.start(scene)
    page.draw_all()
    return RenderResult(page.png(max_side), tuple(page.warnings))


def measure(scene: AdScene) -> MeasuredAd:
    """Draw the scene like render() and say how its words can be read."""
    return measured_page(scene).measured()


def measured_page(scene: AdScene) -> "Page":
    """The drawn page, with its words measured."""
    page = Page.start(scene)
    page.spots = []
    page.draw_all()
    return page


def render_ad(scene: AdScene) -> bytes:
    """Only the PNG bytes of render(); its warnings are in the log."""
    return render(scene).png


@dataclass
class Page:
    """One ad while it is drawn: the big canvas, where each piece goes, and what went wrong so far.

    app.rendering.compositor draws the arrangements of the playbook on the same page.

    Attributes:
        spots: The pieces with words as they are drawn; None when nobody asked for them.
        product: Where the product was drawn.
        shown_photo: The part of the photo that is shown and its box; None when there is no photo to see.
        stands_free: Whether that photo is shown without its background.
        covers: Where something was drawn after the product.
    """

    scene: AdScene
    image: Image.Image
    draw: ImageDraw.ImageDraw
    layout: dict[str, list[float]]
    font_pct: dict[str, float]
    changes: Overrides
    warnings: list[RenderWarning]
    spots: list[TextSpot] | None = field(default=None, kw_only=True)
    product: Box | None = field(default=None, kw_only=True)
    shown_photo: tuple[Box, Box] | None = field(default=None, kw_only=True)
    stands_free: bool = field(default=False, kw_only=True)
    covers: list[Box] = field(default_factory=list, kw_only=True)

    @classmethod
    def start(cls, scene: AdScene) -> "Page":
        """An empty page in the template's colour, with the seller's changes to the standard places."""
        width, height, _ = SIZES[scene.size]
        layout, font_pct, changes = apply_layout(LAYOUTS[scene.size], FONT_PCT[scene.size], scene.layout)
        plain = changes.bg_color or TEMPLATES[scene.template][0]
        image = Image.new("RGB", (width * SCALE, height * SCALE), plain)
        return cls(scene, image, ImageDraw.Draw(image), layout, font_pct, changes, [])

    def draw_all(self) -> None:
        """Everything, from the back to the front."""
        self.draw_background()
        self.draw_photo()
        self.draw_logo()
        self.draw_headline_and_tagline()
        self.draw_button(self.draw_price())
        for number, extra in enumerate(self.changes.extras, start=1):
            self.draw_extra(extra, number)

    # --- measuring the words -------------------------------------------------------------------------------------

    def note(
        self, piece: str, box: Box, font: TextFont, ink: str, fill: str | None = None, main: Box | None = None
    ) -> None:
        """Keep how a piece can be read. Call it before its words are drawn, for the ground they will stand on.

        Args:
            piece: Its name.
            box: The space of its words.
            font: The font of its largest words.
            ink: Their colour.
            fill: The colour of the shape behind them; None when they stand on the picture.
            main: The space of its largest words alone, when smaller ones stand beside them.
        """
        if self.spots is None:
            return
        ground = [] if fill else self.backdrop(box)
        inks = {one: contrast(fill, one) if fill else lowest_contrast(ground, one) for one in (ink, *_PLAIN_INKS)}
        better = max(_PLAIN_INKS, key=lambda one: inks[one])
        self.spots.append(
            TextSpot(
                piece,
                self.area(box),
                pixels=font.size / SCALE,
                bold=font.weight >= _BOLD,
                contrast=inks[ink],
                unevenness=0.0 if fill else self.unevenness(box),
                on_shape=fill is not None,
                better_ink=better,
                better_contrast=inks[better],
                at=self.place_of(piece),
                main=self.area(main) if main else None,
            )
        )

    def cover(self, box: Box, reach: float = 2 * SCALE) -> None:
        """Keep that something is drawn here, and how far it may reach out of its box, in pixels."""
        self.covers.append((box[0] - reach, box[1] - reach, box[2] + reach, box[3] + reach))

    def placement(self) -> Placement | None:
        """Where the finished picture shows which part of the photo; None when it shows none."""
        if self.shown_photo is None:
            return None
        part, place = self.shown_photo
        return placed(part, place, self.covers, SCALE, stands_free=self.stands_free)

    def place_of(self, piece: str) -> tuple[float, float]:
        """Where the layout puts a noted piece, in percent."""
        if piece in self.layout:
            left, top = self.layout[piece][:2]
            return left, top
        extra = self.changes.extras[int(piece.rsplit(" ", 1)[1]) - 1]
        return extra["x"], extra["y"]

    def measured(self) -> MeasuredAd:
        """What was noted while the ad was drawn."""
        size = AdSize(self.scene.size)
        edges = load_playbook().safe_zones[size]
        safe = Area(edges.left, edges.top, _WHOLE - edges.right, _WHOLE - edges.bottom)
        return MeasuredAd(size, tuple(self.spots or ()), self.area(self.product) if self.product else None, safe)

    def area(self, box: Box) -> Area:
        """A box of the canvas in percent, cut at the edges of the picture."""
        left, right = (min(max(one / self.width * _WHOLE, 0), _WHOLE) for one in (box[0], box[2]))
        top, bottom = (min(max(one / self.height * _WHOLE, 0), _WHOLE) for one in (box[1], box[3]))
        return Area(left, top, right, bottom)

    def within(self, box: Box) -> tuple[int, int, int, int] | None:
        """The whole pixels of a box that are on the canvas; None when there are none."""
        left, top = max(math.floor(box[0]), 0), max(math.floor(box[1]), 0)
        right, bottom = min(math.ceil(box[2]), self.width), min(math.ceil(box[3]), self.height)
        return (left, top, right, bottom) if left < right and top < bottom else None

    def backdrop(self, box: Box) -> set[tuple[int, int, int]]:
        """The colours behind a box, one for each square of about a letter's size."""
        inside = self.within(box)
        if inside is None:
            return set()
        left, top, right, bottom = inside
        grid = max(round((right - left) / _CELL), 1), max(round((bottom - top) / _CELL), 1)
        small = self.image.resize(grid, Image.Resampling.BOX, box=inside)
        found = small.getcolors(grid[0] * grid[1]) or []
        return {(colour[0], colour[1], colour[2]) for _, colour in found if isinstance(colour, tuple)}

    def unevenness(self, box: Box) -> float:
        """How much the brightness behind a box varies, from 0 (one colour) to 0.5 (half black, half white)."""
        inside = self.within(box)
        if inside is None:
            return 0.0
        return float(ImageStat.Stat(self.image.crop(inside).convert("L")).stddev[0]) / 255

    # --- where things go -----------------------------------------------------------------------------------------

    @property
    def width(self) -> int:
        """The width of the canvas in pixels."""
        return self.image.width

    @property
    def height(self) -> int:
        """The height of the canvas in pixels."""
        return self.image.height

    def shown(self, piece: str) -> bool:
        """Whether the piece is drawn at all."""
        return piece not in self.changes.hidden

    def font_size(self, piece: str) -> int:
        """The wanted size of its words in pixels."""
        return round(self.font_pct[piece] / 100 * self.width)

    def position(self, piece: str) -> tuple[int, int]:
        """Its top left corner."""
        left, top = self.layout[piece][:2]
        return round(left / 100 * self.width), round(top / 100 * self.height)

    def photo_box(self) -> tuple[int, int, int, int]:
        """Left, top, width and height of the photo."""
        width, height = self.layout["photo"][2:]
        left, top = self.position("photo")
        return left, top, max(round(width / 100 * self.width), 1), max(round(height / 100 * self.height), 1)

    # --- pictures ------------------------------------------------------------------------------------------------

    def readable(self, code: WarningCode, read: Callable[[], Image.Image]) -> Image.Image | None:
        """The picture, or None with a warning when its bytes are damaged.

        Pillow raises many kinds of errors for damaged files, so all count, except running out of memory: that says
        nothing about the picture, and an ad without its photo must not be the answer to it.
        """
        try:
            return read()
        except MemoryError:
            raise
        except Exception as exc:
            log.warning("render: %s (%s)", code, type(exc).__name__, exc_info=True)
            self.warnings.append(RenderWarning(code, _MESSAGES[code]))
            return None

    def draw_background(self) -> None:
        """The scene's own background, with a panel for the words unless the seller wants none."""
        if self.paste_background() and self.changes.panel:
            self.draw_panel()

    def paste_background(self) -> bool:
        """Put the scene's own background on the canvas; False when there is none that can be read."""
        data = self.scene.background
        if not data:
            return False
        picture = self.readable(WarningCode.BACKGROUND_UNREADABLE, lambda: _cover(data, self.width, self.height))
        if picture is None:
            return False
        self.image.paste(picture, (0, 0))
        return True

    def draw_panel(self) -> None:
        """A soft panel of the ad's colour behind the words, so they stay readable on any picture."""
        photo_left, photo_top, photo_width, photo_height = self.photo_box()
        left, top = 0, 0
        if self.shown("photo"):
            if self.layout["photo"][2] < _FULL_WIDTH:
                left = photo_left + photo_width
            else:
                top = photo_top + photo_height
        left, top = min(left, self.width - 1), min(top, self.height - 1)
        colour = self.changes.bg_color or TEMPLATES[self.scene.template][0]
        panel = Image.new("RGBA", (self.width - left, self.height - top), colour + "e0")
        self.image.paste(panel, (left, top), panel)

    def draw_photo(self) -> None:
        """The product photo, cropped to its box, or the product without its background standing in it."""
        if not self.shown("photo"):
            return
        left, top, width, height = self.photo_box()
        if self.scene.cutout:
            air_x, air_y = round(width * _AIR), round(height * _AIR)
            left, top, width, height = left + air_x, top + air_y, width - 2 * air_x, height - 2 * air_y
        picture = self.photo_or_stand_in(max(width, 1), max(height, 1))
        self.show(picture, left, top)
        if picture.mode == "RGBA":
            self.stand(picture, left, top)
        else:
            self.image.paste(picture, (left, top))
            self.product = left, top, left + picture.width, top + picture.height

    def show(self, picture: Image.Image, left: int, top: int) -> None:
        """Keep which part of the photo goes where; a stand-in shows none."""
        if part := picture.info.get(SHOWN_PART):
            self.shown_photo = part, (left, top, left + picture.width, top + picture.height)
            self.stands_free = picture.mode == "RGBA"

    def stand(self, product: Image.Image, left: int, top: int) -> None:
        """Paint a cutout with its shadow under it."""
        if seen := product.getchannel("A").getbbox():
            self.product = left + seen[0], top + seen[1], left + seen[2], top + seen[3]
            self.draw_shadow(left + seen[0], left + seen[2], top + seen[3])
        self.image.paste(product, (left, top), product)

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

    def photo_or_stand_in(self, width: int, height: int) -> Image.Image:
        """The photo made ready for a box, or the drawn stand-in when there is none that can be read."""
        data = self.scene.cutout or self.scene.photo
        picture = None
        if data:
            picture = self.readable(WarningCode.PHOTO_UNREADABLE, lambda: self.displayed_photo(data, width, height))
        return picture or _placeholder(width, height)

    def displayed_photo(self, data: bytes, width: int, height: int) -> Image.Image:
        """The copy of the photo that is shown: cropped to the box, or whole when it has no background."""
        if self.scene.cutout and (product := cut_out(data, width, height, self.changes.photo_focus)):
            return product
        return _cover(data, width, height, self.changes.photo_focus)

    def draw_logo(self) -> None:
        """The brand's own logo; nothing is drawn when the brand has none."""
        mark = self.read_logo()
        if mark is None:
            return
        ratio = min(max(round(self.font_size("logo") * 2.6), 8) / mark.height, self.width * 0.3 / mark.width)
        size = max(round(mark.width * ratio), 1), max(round(mark.height * ratio), 1)
        mark = mark.resize(size, Image.Resampling.LANCZOS)
        left, top = self.position("logo")
        self.cover((left, top, left + mark.width, top + mark.height))
        self.image.paste(mark, (left, top), mark)

    def read_logo(self) -> Image.Image | None:
        """The logo in its own size; None when it is hidden, missing or cannot be read."""
        data = self.scene.logo
        if not data or not self.shown("logo"):
            return None
        return self.readable(WarningCode.LOGO_UNREADABLE, lambda: _logo(data))

    # --- words ---------------------------------------------------------------------------------------------------

    def draw_headline_and_tagline(self) -> None:
        """Both texts, each with the room down to the next piece."""
        price_top = self.position("price")[1]
        gap, floor = self.height * 0.02, self.height * 0.95
        below_headline = self.position("tagline")[1] if self.shown("tagline") else floor
        self.draw_block("headline", 700, 1.15, below_headline - gap)
        tagline_right = self.layout["tagline"][0] + self.layout["tagline"][2]
        price_is_below = self.shown("price") and self.layout["price"][0] < tagline_right
        self.draw_block("tagline", 400, 1.3, price_top - gap if price_is_below else floor)

    def draw_block(self, piece: str, weight: int, leading: float, bottom: float) -> None:
        """Wrapped words from the place of the piece down to a lower edge."""
        if not self.shown(piece):
            return
        left, top = self.position(piece)
        width = self.layout[piece][2] / 100 * self.width
        text = getattr(self.scene, piece)
        font, lines, line_height = _fit(text, self.font_size(piece), weight, width, bottom - top, leading)
        ink = self.changes.colors.get(piece, TEMPLATES[self.scene.template][1])
        words = _around(lines, font, left, top, line_height)
        self.note(piece, words, font, ink)
        self.cover(words, font.size / 2)
        for number, line in enumerate(lines):
            font.draw_below(self.draw, (left, top + number * line_height), line, ink)

    def draw_price(self) -> Box | None:
        """The price badge with the struck-through old price and the unit; returns where it is."""
        if not self.shown("price"):
            return None
        paper = TEMPLATES[self.scene.template][0]
        em = self.font_size("price")
        font, unit_font, old_font = text_font(em, 700), text_font(round(em * 0.5), 500), text_font(round(em * 0.6), 400)
        amount, old, unit = self.scene.price.strip(), self.scene.original_price.strip(), self.scene.unit.strip()
        gap, side = em * 0.4, em * 0.7
        old_width = old_font.getlength(old) + gap if old else 0
        unit_width = unit_font.getlength(unit) + gap if unit else 0
        width = old_width + font.getlength(amount) + unit_width + side * 2
        height = em * 1.3 + em * 0.3
        left, top = self.position("price")
        x = min(left, self.width * 0.97 - width)  # keep the price inside the picture
        box = (x, top, x + width, top + height)
        self.cover(box)
        self.draw.rounded_rectangle(box, radius=em * 0.5, fill=self.fill("price"))
        ink = self.changes.colors.get("price", paper)
        start = x + side + old_width
        amount_box = (start, top, start + font.getlength(amount), top + height) if old or unit else None
        self.note("price", (x + side, top, x + width - side, top + height), font, ink, self.fill("price"), amount_box)
        x, middle = x + side, top + height / 2
        if old:
            old_font.draw_centred(self.draw, (x, middle), old, ink)
            self.draw.line((x, middle, x + old_font.getlength(old), middle), fill=ink, width=max(em // 18, 2))
            x += old_width
        font.draw_centred(self.draw, (x, middle), amount, ink)
        if unit:
            x += font.getlength(amount) + gap
            unit_font.draw_centred(self.draw, (x, middle), unit, ink)
        return box

    def draw_button(self, price: Box | None) -> None:
        """The button; it moves under the price where the two would touch."""
        if not self.shown("button"):
            return
        paper = TEMPLATES[self.scene.template][0]
        em = self.font_size("button")
        font, label = text_font(em, 700), self.scene.cta.strip()
        width, height = font.getlength(label) + em * 2.2, em * 2.0
        x: float
        y: float
        x, y = self.position("button")
        if price is not None and _overlap((x, y, x + width, y + height), price, self.width * 0.015):
            x, y = price[0], price[3] + self.height * 0.02  # a long price pushes the button under it
        x = min(x, self.width * 0.97 - width)
        self.cover((x, y, x + width, y + height))
        self.draw.rounded_rectangle((x, y, x + width, y + height), radius=em * 0.6, fill=self.fill("button"))
        ink = self.changes.colors.get("button", paper)
        words = (x + em * 1.1, y, x + width - em * 1.1, y + height)
        self.note("button", words, font, ink, self.fill("button"))
        font.draw_centred(self.draw, (x + em * 1.1, y + em), label, ink)

    def fill(self, piece: str) -> str:
        """The colour of the shape behind the price or the button."""
        return self.changes.fills.get(piece, TEMPLATES[self.scene.template][2])

    def draw_extra(self, extra: ExtraText, number: int) -> None:
        """One line of text the user added; the number names it in the checks."""
        left, top = round(extra["x"] / 100 * self.width), round(extra["y"] / 100 * self.height)
        size, width = round(extra["fs"] / 100 * self.width), extra["w"] / 100 * self.width
        font, lines, line_height = _fit(extra["text"], size, 500, width, self.height * 0.97 - top, 1.3)
        ink = extra["color"] or TEMPLATES[self.scene.template][1]
        words = _around(lines, font, left, top, line_height)
        self.note(f"extra text {number}", words, font, ink)
        self.cover(words, font.size / 2)
        for row, line in enumerate(lines):
            font.draw_below(self.draw, (left, top + row * line_height), line, ink)

    def finished(self, max_side: int | None = None) -> Image.Image:
        """The canvas scaled down to the ad's real size, or further, until its longer side is max_side."""
        width, height, _ = SIZES[self.scene.size]
        if max_side is not None and max_side < max(width, height):
            ratio = max_side / max(width, height)
            width, height = round(width * ratio), round(height * ratio)
        return self.image.resize((width, height), Image.Resampling.LANCZOS)

    def png(self, max_side: int | None = None) -> bytes:
        """The finished picture as PNG bytes."""
        out = io.BytesIO()
        self.finished(max_side).save(out, format="PNG")
        return out.getvalue()


def _overlap(one: Box, other: Box, gap: float) -> bool:
    """Whether two boxes touch or come closer than the gap."""
    return one[0] < other[2] + gap and one[2] > other[0] - gap and one[1] < other[3] + gap and one[3] > other[1] - gap


def lowest_contrast(cells: Iterable[tuple[int, int, int]], ink: str) -> float:
    """The contrast of a colour with the one of the cells that is closest to it."""
    return min((contrast("#{:02x}{:02x}{:02x}".format(*cell), ink) for cell in cells), default=math.inf)


def _around(lines: list[str], font: TextFont, left: float, top: float, line_height: float) -> Box:
    """The space of wrapped words."""
    return left, top, left + max(map(font.getlength, lines), default=0), top + len(lines) * line_height
