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
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

from PIL import Image, ImageDraw, ImageFilter, ImageOps, features

from app.rendering import fitting
from app.rendering.cutout import cut_out
from app.rendering.fonts import TextFont, text_font
from app.rendering.layout import ExtraText, Overrides, apply_layout
from app.rendering.result import RenderResult, RenderWarning, WarningCode
from app.rendering.scene import FONT_PCT, LAYOUTS, SIZES, TEMPLATES, AdScene

SCALE = 2
MIN_SHRINK = fitting.MIN_SHRINK
PREVIEW_MAX_SIDE = 600  # pixels: sharp enough to edit on, and a tenth of the bytes of the finished picture
_PROBE_SIDE = 64  # pixels: large enough to decode the whole file, small enough to be quick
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
        return img.crop((left, top, left + box_w, top + box_h))
    horizontal = img.width > box_w
    left = _focus_offset(img, img.width - box_w, True) if horizontal else 0
    top = 0 if horizontal else _focus_offset(img, img.height - box_h, False)
    return img.crop((left, top, left + box_w, top + box_h))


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
    page.draw_background()
    page.draw_photo()
    page.draw_logo()
    page.draw_headline_and_tagline()
    page.draw_button(page.draw_price())
    for extra in page.changes.extras:
        page.draw_extra(extra)
    return RenderResult(page.png(max_side), tuple(page.warnings))


def render_ad(scene: AdScene) -> bytes:
    """Only the PNG bytes of render(); its warnings are in the log."""
    return render(scene).png


@dataclass
class Page:
    """One ad while it is drawn: the big canvas, where each piece goes, and what went wrong so far.

    app.rendering.compositor draws the arrangements of the playbook on the same page.
    """

    scene: AdScene
    image: Image.Image
    draw: ImageDraw.ImageDraw
    layout: dict[str, list[float]]
    font_pct: dict[str, float]
    changes: Overrides
    warnings: list[RenderWarning]

    @classmethod
    def start(cls, scene: AdScene) -> "Page":
        """An empty page in the template's colour, with the seller's changes to the standard places."""
        width, height, _ = SIZES[scene.size]
        layout, font_pct, changes = apply_layout(LAYOUTS[scene.size], FONT_PCT[scene.size], scene.layout)
        plain = changes.bg_color or TEMPLATES[scene.template][0]
        image = Image.new("RGB", (width * SCALE, height * SCALE), plain)
        return cls(scene, image, ImageDraw.Draw(image), layout, font_pct, changes, [])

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
        if picture.mode == "RGBA":
            self.stand(picture, left, top)
        else:
            self.image.paste(picture, (left, top))

    def stand(self, product: Image.Image, left: int, top: int) -> None:
        """Paint a cutout with its shadow under it."""
        if seen := product.getchannel("A").getbbox():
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
        self.image.paste(mark, self.position("logo"), mark)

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
        for number, line in enumerate(lines):
            font.draw_below(self.draw, (left, top + number * line_height), line, ink)

    def draw_price(self) -> Box | None:
        """The price badge with the struck-through old price and the unit; returns where it is."""
        if not self.shown("price"):
            return None
        paper, _, accent = TEMPLATES[self.scene.template]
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
        self.draw.rounded_rectangle(box, radius=em * 0.5, fill=self.changes.fills.get("price", accent))
        ink = self.changes.colors.get("price", paper)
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
        paper, _, accent = TEMPLATES[self.scene.template]
        em = self.font_size("button")
        font, label = text_font(em, 700), self.scene.cta.strip()
        width, height = font.getlength(label) + em * 2.2, em * 2.0
        x: float
        y: float
        x, y = self.position("button")
        if price is not None and _overlap((x, y, x + width, y + height), price, self.width * 0.015):
            x, y = price[0], price[3] + self.height * 0.02  # a long price pushes the button under it
        x = min(x, self.width * 0.97 - width)
        fill = self.changes.fills.get("button", accent)
        self.draw.rounded_rectangle((x, y, x + width, y + height), radius=em * 0.6, fill=fill)
        ink = self.changes.colors.get("button", paper)
        font.draw_centred(self.draw, (x + em * 1.1, y + em), label, ink)

    def draw_extra(self, extra: ExtraText) -> None:
        """One line of text the user added."""
        left, top = round(extra["x"] / 100 * self.width), round(extra["y"] / 100 * self.height)
        size, width = round(extra["fs"] / 100 * self.width), extra["w"] / 100 * self.width
        font, lines, line_height = _fit(extra["text"], size, 500, width, self.height * 0.97 - top, 1.3)
        ink = extra["color"] or TEMPLATES[self.scene.template][1]
        for number, line in enumerate(lines):
            font.draw_below(self.draw, (left, top + number * line_height), line, ink)

    def png(self, max_side: int | None = None) -> bytes:
        """The canvas scaled down to the ad's real size, or further, until its longer side is max_side."""
        width, height, _ = SIZES[self.scene.size]
        if max_side is not None and max_side < max(width, height):
            ratio = max_side / max(width, height)
            width, height = round(width * ratio), round(height * ratio)
        out = io.BytesIO()
        self.image.resize((width, height), Image.Resampling.LANCZOS).save(out, format="PNG")
        return out.getvalue()


def _overlap(one: Box, other: Box, gap: float) -> bool:
    """Whether two boxes touch or come closer than the gap."""
    return one[0] < other[2] + gap and one[2] > other[0] - gap and one[1] < other[3] + gap and one[3] > other[1] - gap
