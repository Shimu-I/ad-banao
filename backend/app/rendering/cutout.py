"""The displayed copy of a product photo whose surroundings are clear: shown whole, with a soft edge.

The stored bytes are never changed, and no colour of the product is.
"""

import io

from PIL import Image, ImageFilter, ImageOps

FEATHER = 1.2
"""How far the edge is softened, in pixels of the big canvas: one to two pixels of the finished ad."""
_EDGE = 3  # pixels: this window takes one pixel off the edge, where the old surroundings still shine through
_OPAQUE = 255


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
    img = img.crop(product)
    x, y, zoom = focus or (50.0, 100.0, 1.0)
    ratio = min(box_w / img.width, box_h / img.height) * zoom
    size = max(round(img.width * ratio), 1), max(round(img.height * ratio), 1)
    img = img.resize(size, Image.Resampling.LANCZOS, reducing_gap=3.0)
    left, top = round((img.width - box_w) * x / 100), round((img.height - box_h) * y / 100)
    placed = img.crop((left, top, left + box_w, top + box_h))
    edge = placed.getchannel("A").filter(ImageFilter.MinFilter(_EDGE)).filter(ImageFilter.GaussianBlur(FEATHER))
    placed.putalpha(edge)
    return placed
