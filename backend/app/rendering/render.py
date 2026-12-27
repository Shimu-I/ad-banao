"""Draws an AdScene as a PNG with Pillow.

The picture is drawn at twice the size and scaled down, which keeps the edges of shapes smooth. The user's
photo is only cropped to fit its box here; the original bytes are never changed. Text that is too long for
its space is made smaller, and shortened with "..." only as a last resort, so nothing runs off the picture.

A photo, background or logo that cannot be read does not stop the ad: it is left out (the photo gets a drawn stand-in)
and named in the result's warnings. Any other fault is raised.
"""

import io
import logging
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import cast

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, features

from app.rendering.layout import ExtraText, Overrides, apply_layout
from app.rendering.result import RenderResult, RenderWarning, WarningCode
from app.rendering.scene import FONT_PCT, LAYOUTS, SIZES, TEMPLATES, AdScene

FONT_FILE = Path(__file__).parent / "fonts" / "DMSans-Variable.ttf"
SCALE = 2
PREVIEW_MAX_SIDE = 600  # pixels: sharp enough to edit on, and a tenth of the bytes of the finished picture
MIN_SHRINK = 0.55
_PROBE_SIDE = 64  # pixels: large enough to decode the whole file, small enough to be quick
_FULL_WIDTH = 100  # percent: a photo this wide leaves no room beside it for the panel
# The bundled font has no taka sign yet (Bangla fonts come later), so it is written as "Tk" instead of drawing a box.
GLYPH_FALLBACKS = {"৳": "Tk "}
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


@lru_cache(maxsize=64)
def _font(px: int, weight: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(FONT_FILE), max(px, 1))
    font.set_variation_by_axes([min(max(px / SCALE * 0.5, 9), 40), weight])
    return font


def _safe(text: str) -> str:
    for char, plain in GLYPH_FALLBACKS.items():
        text = text.replace(char, plain)
    return text.strip()


def _lines(text: str, font: ImageFont.FreeTypeFont, width: float) -> list[str]:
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


def _fit(
    text: str, px: int, weight: int, width: float, height: float, leading: float
) -> tuple[ImageFont.FreeTypeFont, list[str], float]:
    """The biggest size, down to a floor, at which the wrapped text fits the box."""
    size = float(px)
    while True:
        font = _font(round(size), weight)
        lines = _lines(text, font, width)
        line_h = round(size) * leading
        if len(lines) * line_h <= height or size <= px * MIN_SHRINK:
            break
        size *= 0.94
    max_lines = max(int(height // line_h), 1)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and font.getlength(last + "...") > width:
            last = last[:-1].rstrip()
        lines[-1] = last + "..."
    return font, lines, line_h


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
    page = _Page.start(scene)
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
class _Page:
    """One ad while it is drawn: the big canvas, where each piece goes, and what went wrong so far."""

    scene: AdScene
    image: Image.Image
    draw: ImageDraw.ImageDraw
    layout: dict[str, list[float]]
    font_pct: dict[str, float]
    changes: Overrides
    warnings: list[RenderWarning]

    @classmethod
    def start(cls, scene: AdScene) -> "_Page":
        width, height, _ = SIZES[scene.size]
        layout, font_pct, changes = apply_layout(LAYOUTS[scene.size], FONT_PCT[scene.size], scene.layout)
        plain = changes.bg_color or TEMPLATES[scene.template][0]
        image = Image.new("RGB", (width * SCALE, height * SCALE), plain)
        return cls(scene, image, ImageDraw.Draw(image), layout, font_pct, changes, [])

    # --- where things go -----------------------------------------------------------------------------------------

    @property
    def width(self) -> int:
        return self.image.width

    @property
    def height(self) -> int:
        return self.image.height

    def shown(self, piece: str) -> bool:
        return piece not in self.changes.hidden

    def font_size(self, piece: str) -> int:
        return round(self.font_pct[piece] / 100 * self.width)

    def position(self, piece: str) -> tuple[int, int]:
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
        data = self.scene.background
        if not data:
            return
        picture = self.readable(WarningCode.BACKGROUND_UNREADABLE, lambda: _cover(data, self.width, self.height))
        if picture is None:
            return
        self.image.paste(picture, (0, 0))
        if self.changes.panel:
            self.draw_panel()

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
        if not self.shown("photo"):
            return
        data = self.scene.photo
        left, top, width, height = self.photo_box()
        picture = None
        if data:
            picture = self.readable(
                WarningCode.PHOTO_UNREADABLE, lambda: _cover(data, width, height, self.changes.photo_focus)
            )
        self.image.paste(picture or _placeholder(width, height), (left, top))

    def draw_logo(self) -> None:
        """The brand's own logo; nothing is drawn when the brand has none."""
        data = self.scene.logo
        if not data or not self.shown("logo"):
            return
        mark = self.readable(WarningCode.LOGO_UNREADABLE, lambda: _logo(data))
        if mark is None:
            return
        ratio = min(max(round(self.font_size("logo") * 2.6), 8) / mark.height, self.width * 0.3 / mark.width)
        size = max(round(mark.width * ratio), 1), max(round(mark.height * ratio), 1)
        mark = mark.resize(size, Image.Resampling.LANCZOS)
        self.image.paste(mark, self.position("logo"), mark)

    # --- words ---------------------------------------------------------------------------------------------------

    def draw_headline_and_tagline(self) -> None:
        price_top = self.position("price")[1]
        gap, floor = self.height * 0.02, self.height * 0.95
        below_headline = self.position("tagline")[1] if self.shown("tagline") else floor
        self.draw_block("headline", 700, 1.15, below_headline - gap)
        tagline_right = self.layout["tagline"][0] + self.layout["tagline"][2]
        price_is_below = self.shown("price") and self.layout["price"][0] < tagline_right
        self.draw_block("tagline", 400, 1.3, price_top - gap if price_is_below else floor)

    def draw_block(self, piece: str, weight: int, leading: float, bottom: float) -> None:
        if not self.shown(piece):
            return
        left, top = self.position(piece)
        width = self.layout[piece][2] / 100 * self.width
        text = _safe(getattr(self.scene, piece))
        font, lines, line_height = _fit(text, self.font_size(piece), weight, width, bottom - top, leading)
        ink = self.changes.colors.get(piece, TEMPLATES[self.scene.template][1])
        for number, line in enumerate(lines):
            self.draw.text((left, top + number * line_height), line, font=font, fill=ink)

    def draw_price(self) -> Box | None:
        """The price badge with the struck-through old price and the unit; returns where it is."""
        if not self.shown("price"):
            return None
        paper, _, accent = TEMPLATES[self.scene.template]
        em = self.font_size("price")
        font, unit_font, old_font = _font(em, 700), _font(round(em * 0.5), 500), _font(round(em * 0.6), 400)
        amount, old, unit = _safe(self.scene.price), _safe(self.scene.original_price), self.scene.unit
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
            self.draw.text((x, middle), old, font=old_font, fill=ink, anchor="lm")
            self.draw.line((x, middle, x + old_font.getlength(old), middle), fill=ink, width=max(em // 18, 2))
            x += old_width
        self.draw.text((x, middle), amount, font=font, fill=ink, anchor="lm")
        if unit:
            x += font.getlength(amount) + gap
            self.draw.text((x, middle), _safe(unit), font=unit_font, fill=ink, anchor="lm")
        return box

    def draw_button(self, price: Box | None) -> None:
        if not self.shown("button"):
            return
        paper, _, accent = TEMPLATES[self.scene.template]
        em = self.font_size("button")
        font, label = _font(em, 700), _safe(self.scene.cta)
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
        self.draw.text((x + em * 1.1, y + em), label, font=font, fill=ink, anchor="lm")

    def draw_extra(self, extra: ExtraText) -> None:
        """One line of text the user added."""
        left, top = round(extra["x"] / 100 * self.width), round(extra["y"] / 100 * self.height)
        size, width = round(extra["fs"] / 100 * self.width), extra["w"] / 100 * self.width
        font, lines, line_height = _fit(_safe(extra["text"]), size, 500, width, self.height * 0.97 - top, 1.3)
        ink = extra["color"] or TEMPLATES[self.scene.template][1]
        for number, line in enumerate(lines):
            self.draw.text((left, top + number * line_height), line, font=font, fill=ink)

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
