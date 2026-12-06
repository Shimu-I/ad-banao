"""Takes the background off a product photo when that background is plain, as in studio shots.

This is a simple method with no model download: starting from the photo's edges it floods outwards over pixels
that are close in colour, and everything it reaches is background. It works well on plain or softly shaded
backdrops and can fail when the product is the same colour as the backdrop. The result is a copy with a see-through
background; the stored original is never changed. A stronger AI method (BiRefNet-lite, see docs/33) can replace
this later behind the same function.
"""

import io

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

WORK_SIDE = 700
MARK = (255, 0, 255)
TOLERANCE = 24
SEED_EVERY = 14
FRONTIER_ROUNDS = 0
FRONTIER_STEP = 6


def _flood_bg(work: Image.Image, seeds: list[tuple[int, int]]) -> None:
    """Paints MARK over every pixel reachable from the seeds through small colour steps from the seed's own colour."""
    for pt in seeds:
        if work.getpixel(pt) != MARK:
            ImageDraw.floodfill(work, pt, MARK, thresh=TOLERANCE)


def remove_plain_background(photo: bytes) -> Image.Image:
    """The photo as RGBA with the plain background made transparent.

    First the fill starts from the photo's edges. A shaded backdrop is lighter in the middle than at the edges, so
    a few more rounds start from the frontier of what was already removed: each round reaches a little further
    along the shading but stops at the same size of colour change that stopped the first, so the subject is safe."""
    with Image.open(io.BytesIO(photo)) as src:
        full = ImageOps.exif_transpose(src).convert("RGB")
    scale = min(WORK_SIDE / max(full.size), 1)
    work = full.resize((max(round(full.width * scale), 1), max(round(full.height * scale), 1)), Image.BILINEAR)
    work = work.filter(ImageFilter.GaussianBlur(1.4))  # paper grain and noise should not stop the fill
    w, h = work.size
    seeds = [(x, 0) for x in range(0, w, SEED_EVERY)] + [(x, h - 1) for x in range(0, w, SEED_EVERY)]
    seeds += [(0, y) for y in range(0, h, SEED_EVERY)] + [(w - 1, y) for y in range(0, h, SEED_EVERY)]
    _flood_bg(work, seeds)
    for _ in range(FRONTIER_ROUNDS):
        marked = Image.eval(
            ImageChops.difference(work, Image.new("RGB", work.size, MARK)).convert("L"), lambda v: 255 if v == 0 else 0
        )
        frontier = ImageChops.subtract(marked, marked.filter(ImageFilter.MinFilter(3)))
        fpx, mpx = frontier.load(), marked.load()
        new_seeds = []
        for y in range(2, h - 2, FRONTIER_STEP):
            for x in range(2, w - 2, FRONTIER_STEP):
                if fpx[x, y]:
                    for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
                        if not mpx[x + dx, y + dy]:
                            new_seeds.append((x + dx, y + dy))
                            break
        if not new_seeds:
            break
        _flood_bg(work, new_seeds)
    background = Image.eval(
        ImageChops.difference(work, Image.new("RGB", work.size, MARK)).convert("L"), lambda v: 255 if v == 0 else 0
    )
    subject = ImageChops.invert(background).filter(ImageFilter.MedianFilter(5))
    subject = subject.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(3))
    soft = subject.filter(ImageFilter.GaussianBlur(1.5)).resize(full.size, Image.LANCZOS)
    out = full.convert("RGBA")
    out.putalpha(soft)
    return out
