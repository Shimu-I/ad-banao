"""A product without its surroundings: cutting it out of its photo, and showing it whole with a soft edge.

The outline comes from the browser, where a model finds the product (P5-16, ADR 0055). Every colour comes from the
stored photo, so neither the model nor the browser can change the product. The photo's bytes are never changed.
"""

import io

from PIL import Image, ImageChops, ImageFilter, ImageOps

from app.domain.sentences import Said, say

FEATHER = 1.2
"""How far the edge is softened, in pixels of the big canvas: one to two pixels of the finished ad."""
SHOWN_PART = "shown_part"
"""In the `info` of a picture made ready for its box: the part of the upright photo it shows, as shares of its sides.
The check of the finished picture compares that part (app.rendering.product_pixels)."""
_EDGE = 3  # pixels: this window takes one pixel off the edge, where the old surroundings still shine through
_OPAQUE = 255
MAX_SIDE = 1600
"""The longest side of a stored cutout in pixels; an ad shows it smaller."""
_SAME_SHAPE = 0.02  # how far the outline's sides may be off, as a part: browsers round when they make a photo smaller
_LEAST, _MOST = 0.01, 0.99  # how much of the photo a product covers


class CutoutError(Exception):
    """The outline cannot be used. The message is safe to show."""

    def __init__(self, code: str, message: Said) -> None:
        """Keep a code for the page and a sentence for the person."""
        super().__init__(message)
        self.code = code
        self.message = message


def make_cutout(photo: bytes, outline: bytes) -> bytes:
    """The product of this photo on a clear ground, as PNG bytes, at most MAX_SIDE pixels long.

    Args:
        photo: The bytes of the original photo.
        outline: A picture of the same shape whose clear parts say what to leave out. Its colours are not looked at.

    Raises:
        CutoutError: The outline has another shape than the photo, or leaves out nothing or nearly everything.
    """
    with Image.open(io.BytesIO(outline)) as src:
        if not src.has_transparency_data:
            raise CutoutError("no_outline", say("cutout.no_clear_background"))
        kept = src.convert("RGBA").getchannel("A")
    img = _upright(photo)
    if abs(kept.width * img.height / (kept.height * img.width) - 1) > _SAME_SHAPE:
        raise CutoutError("wrong_shape", say("cutout.wrong_shape"))
    alpha = ImageChops.multiply(kept.resize(img.size, Image.Resampling.BILINEAR), img.getchannel("A"))
    covered = sum(alpha.histogram()[_OPAQUE // 2 :]) / (alpha.width * alpha.height)
    if covered < _LEAST:
        raise CutoutError("no_product", say("cutout.no_product"))
    if covered > _MOST:
        raise CutoutError("nothing_removed", say("cutout.nothing_removed"))
    img.putalpha(alpha)
    clear = Image.new("RGBA", img.size)
    clear.paste(img, mask=alpha.point(lambda level: _OPAQUE if level else 0))
    out = io.BytesIO()
    clear.save(out, "PNG")
    return out.getvalue()


def is_cutout_of(cutout: bytes, photo: bytes) -> bool:
    """Whether make_cutout() made this picture from this photo: a backup could hold any picture in its place."""
    try:
        again = make_cutout(photo, cutout)
        with Image.open(io.BytesIO(cutout)) as given, Image.open(io.BytesIO(again)) as right:
            return given.size == right.size and given.convert("RGBA").tobytes() == right.tobytes()
    except (CutoutError, OSError, ValueError, SyntaxError):  # what Pillow raises for damaged files
        return False


def _upright(photo: bytes) -> Image.Image:
    """The photo the right way up, not longer than MAX_SIDE, with the parts that are clear already."""
    with Image.open(io.BytesIO(photo)) as src:
        src.draft("RGB", (MAX_SIDE, MAX_SIDE))  # a big JPEG is decoded smaller, which saves memory
        img = ImageOps.exif_transpose(src).convert("RGBA")
    img.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    return img


def cut_out(photo: bytes, box_w: int, box_h: int, focus: tuple[float, float, float] | None) -> Image.Image | None:
    """The product as it stands in its box, on a clear ground; None when the photo has no clear parts.

    It stands in the middle of the lower edge, as big as the box allows. With a focus it is zoomed and moved by the
    same maths as a normal photo.

    Args:
        photo: The bytes of the photo.
        box_w: The width of the box.
        box_h: Its height.
        focus: The part that shows, as the seller chose it: x and y in percent, and the zoom.
    """
    with Image.open(io.BytesIO(photo)) as src:
        if not src.has_transparency_data:
            return None
        img = ImageOps.exif_transpose(src).convert("RGBA")
    alpha = img.getchannel("A")
    product = alpha.getbbox()
    if product is None or alpha.getextrema()[0] == _OPAQUE:
        return None
    whole = img.size
    img = img.crop(product)
    x, y, zoom = focus or (50.0, 100.0, 1.0)
    ratio = min(box_w / img.width, box_h / img.height) * zoom
    size = max(round(img.width * ratio), 1), max(round(img.height * ratio), 1)
    img = img.resize(size, Image.Resampling.LANCZOS, reducing_gap=3.0)
    left, top = round((img.width - box_w) * x / 100), round((img.height - box_h) * y / 100)
    placed = img.crop((left, top, left + box_w, top + box_h))
    edge = placed.getchannel("A").filter(ImageFilter.MinFilter(_EDGE)).filter(ImageFilter.GaussianBlur(FEATHER))
    placed.putalpha(edge)
    shares = (product[2] - product[0]) / img.width, (product[3] - product[1]) / img.height
    placed.info[SHOWN_PART] = (
        (product[0] + left * shares[0]) / whole[0],
        (product[1] + top * shares[1]) / whole[1],
        (product[0] + (left + box_w) * shares[0]) / whole[0],
        (product[1] + (top + box_h) * shares[1]) / whole[1],
    )
    return placed
