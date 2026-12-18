"""Draws an AdScene as a PNG with Pillow.

The picture is drawn at twice the size and scaled down, which keeps the edges of shapes smooth. The user's
photo is only cropped to fit its box here; the original bytes are never changed. Text that is too long for
its space is made smaller, and shortened with "..." only as a last resort, so nothing runs off the picture.
"""

import io
import threading
from functools import lru_cache
from pathlib import Path
from typing import cast

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from app.rendering.layout import apply_layout
from app.rendering.scene import FONT_PCT, LAYOUTS, SIZES, TEMPLATES, AdScene

FONT_FILE = Path(__file__).parent / "fonts" / "DMSans-Variable.ttf"
SCALE = 2
MIN_SHRINK = 0.55
_FULL_WIDTH = 100  # percent: a photo this wide leaves no room beside it for the panel
# The bundled font has no taka sign yet (Bangla fonts come later), so it is written as "Tk" instead of drawing a box.
GLYPH_FALLBACKS = {"৳": "Tk "}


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


_RENDER_LOCK = (
    threading.Lock()
)  # one picture at a time, so quick edits cannot pile up and run the small server out of memory


def render_ad(scene: AdScene) -> bytes:
    """Draw the scene and return the ad as PNG bytes; the photo bytes are only cropped, never changed."""
    with _RENDER_LOCK:
        return _render_ad(scene)


def _render_ad(scene: AdScene) -> bytes:
    """The finished ad as PNG bytes."""
    width, height, _ = SIZES[scene.size]
    bg, fg, accent = TEMPLATES[scene.template]
    lay, pct, ov = apply_layout(LAYOUTS[scene.size], FONT_PCT[scene.size], scene.layout)
    hidden, colors = ov.hidden, ov.colors
    canvas = ov.bg_color or bg  # the colour of the ad itself
    W, H = width * SCALE, height * SCALE
    img = Image.new("RGB", (W, H), canvas)
    d = ImageDraw.Draw(img)

    def px(key: str) -> int:
        return round(pct[key] / 100 * W)

    def at(key: str) -> tuple[int, int]:
        return round(lay[key][0] / 100 * W), round(lay[key][1] / 100 * H)

    # photo
    pl, pt, pw, ph = lay["photo"]
    show_photo = "photo" not in hidden
    box = (round(pl / 100 * W), round(pt / 100 * H), max(round(pw / 100 * W), 1), max(round(ph / 100 * H), 1))
    if scene.background:
        try:
            full = _cover(scene.background, W, H)
            img.paste(full, (0, 0))
            # a soft panel of the template colour behind the words, so they stay readable on any picture
            if ov.panel:
                x0, y0 = (
                    (box[0] + box[2], 0)
                    if pw < _FULL_WIDTH and show_photo
                    else (0, box[1] + box[3] if show_photo else 0)
                )
                x0, y0 = min(x0, W - 1), min(y0, H - 1)
                panel = Image.new("RGBA", (W - x0, H - y0), canvas + "e0")
                img.paste(panel, (x0, y0), panel)
        except Exception:
            pass
    if show_photo:
        try:
            art = _cover(scene.photo, box[2], box[3], ov.photo_focus) if scene.photo else _placeholder(box[2], box[3])
        except Exception:  # an unreadable photo must not stop the ad; the upload check already vets real photos
            art = _placeholder(box[2], box[3])
        img.paste(art, (box[0], box[1]))

    # the brand's own logo (nothing is drawn when the brand has none)
    if "logo" not in hidden and scene.logo:
        lx, ly = at("logo")
        try:
            mark = Image.open(io.BytesIO(scene.logo)).convert("RGBA")
            target_h = max(round(px("logo") * 2.6), 8)
            ratio = min(target_h / mark.height, (W * 0.3) / mark.width)
            mark = mark.resize(
                (max(round(mark.width * ratio), 1), max(round(mark.height * ratio), 1)), Image.Resampling.LANCZOS
            )
            img.paste(mark, (lx, ly), mark)
        except Exception:  # an unreadable logo must not stop the ad
            pass

    # headline and tagline
    def block(key: str, weight: int, leading: float, bottom: float) -> None:
        if key in hidden:
            return
        x, y = at(key)
        w = lay[key][2] / 100 * W
        font, lines, line_h = _fit(_safe(getattr(scene, key)), px(key), weight, w, bottom - y, leading)
        for i, line in enumerate(lines):
            d.text((x, y + i * line_h), line, font=font, fill=colors.get(key, fg))

    price_y = at("price")[1]
    block("headline", 700, 1.15, (at("tagline")[1] if "tagline" not in hidden else H * 0.95) - H * 0.02)
    tag_right = lay["tagline"][0] + lay["tagline"][2]
    block(
        "tagline", 400, 1.3, price_y - H * 0.02 if lay["price"][0] < tag_right and "price" not in hidden else H * 0.95
    )

    # price
    price_box: tuple[float, float, float, float] | None = None
    x: float
    y: float
    if "price" not in hidden:
        x, y = at("price")
        pf, unit_f = _font(px("price"), 700), _font(round(px("price") * 0.5), 500)
        amount = _safe(scene.price)
        old = _safe(scene.original_price)
        em = px("price")
        padx, pady = em * 0.7, em * 0.3
        old_f = _font(round(em * 0.6), 400)
        parts_w = (
            (old_f.getlength(old) + em * 0.4 if old else 0)
            + pf.getlength(amount)
            + ((unit_f.getlength(scene.unit) + em * 0.4) if scene.unit else 0)
        )
        x = min(x, W * 0.97 - (parts_w + padx * 2))  # keep the price inside the picture
        price_box = (x, y, x + parts_w + padx * 2, y + em * 1.3 + pady)
        d.rounded_rectangle(price_box, radius=em * 0.5, fill=ov.fills.get("price", accent))
        price_ink = colors.get("price", bg)
        cx, cy = x + padx, y + (em * 1.3 + pady) / 2
        if old:
            d.text((cx, cy), old, font=old_f, fill=price_ink, anchor="lm")
            d.line((cx, cy, cx + old_f.getlength(old), cy), fill=price_ink, width=max(em // 18, 2))
            cx += old_f.getlength(old) + em * 0.4
        d.text((cx, cy), amount, font=pf, fill=price_ink, anchor="lm")
        cx += pf.getlength(amount)
        if scene.unit:
            d.text((cx + em * 0.4, cy), _safe(scene.unit), font=unit_f, fill=price_ink, anchor="lm")

    # button
    if "button" not in hidden:
        x, y = at("button")
        bf, em = _font(px("button"), 700), px("button")
        label = _safe(scene.cta)
        gap = W * 0.015
        btn_w, btn_h = bf.getlength(label) + em * 2.2, em * 2.0
        overlaps = price_box is not None and (
            x < price_box[2] + gap
            and x + btn_w > price_box[0] - gap
            and y < price_box[3] + gap
            and y + btn_h > price_box[1] - gap
        )
        if overlaps and price_box is not None:  # a long price pushes the button under it instead of on top of it
            x, y = price_box[0], price_box[3] + H * 0.02
        x = min(x, W * 0.97 - btn_w)
        d.rounded_rectangle((x, y, x + btn_w, y + btn_h), radius=em * 0.6, fill=ov.fills.get("button", accent))
        d.text((x + em * 1.1, y + em), label, font=bf, fill=colors.get("button", bg), anchor="lm")

    # extra lines of text the user added
    for extra in ov.extras:
        ex, ey = round(extra["x"] / 100 * W), round(extra["y"] / 100 * H)
        font, lines, line_h = _fit(
            _safe(extra["text"]), round(extra["fs"] / 100 * W), 500, extra["w"] / 100 * W, H * 0.97 - ey, 1.3
        )
        for n, line in enumerate(lines):
            d.text((ex, ey + n * line_h), line, font=font, fill=extra["color"] or fg)

    out = io.BytesIO()
    img.resize((width, height), Image.Resampling.LANCZOS).save(out, format="PNG")
    return out.getvalue()
