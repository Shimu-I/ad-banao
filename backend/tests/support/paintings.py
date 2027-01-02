"""Stand-ins for painted backgrounds: soft blobs in the colours that the prompt names."""

import io
import random
import re

from PIL import Image, ImageDraw, ImageFilter

_TONES = {
    "pink": "#e0559a",
    "crimson": "#8b1e3f",
    "red": "#c8202e",
    "orange": "#e88a20",
    "golden yellow": "#ffd400",
    "green": "#1a7a45",
    "teal": "#1a8a8a",
    "blue": "#2a5298",
    "purple": "#7a3aa0",
    "off-white": "#f7f7f5",
    "near black": "#14110f",
    "grey": "#8c8c8c",
}


def _shade(name: str) -> str:
    plain = name.removeprefix("dark ").removeprefix("pale ")
    if name.startswith("pale "):
        return "#f4efe6"
    return (
        {"green": "#0f5132", "blue": "#1d3f6b", "red": "#7a1420"}.get(plain, "#2a1a10")
        if "dark" in name
        else _TONES[plain]
    )


def painting(prompt: str, number: int) -> bytes:
    """A JPEG mostly in the first colour after "Colours:", with shapes that differ from number to number."""
    named = re.search(r"Colours: ([^.]+)", prompt)
    assert named, "the prompt names no colours"
    ground = _shade(named[1].split(", ")[0])
    chance = random.Random(number)  # noqa: S311  (a test picture, no secret)
    picture = Image.new("RGB", (512, 512), ground)
    draw = ImageDraw.Draw(picture)
    red, green, blue = picture.getpixel((0, 0))
    for _ in range(6):
        change = chance.choice((-22, 22))
        x, y, size = chance.randrange(512), chance.randrange(512), chance.randrange(90, 200)
        fill = tuple(min(255, max(0, part + change)) for part in (red, green, blue))
        draw.ellipse((x - size, y - size, x + size, y + size), fill=fill)
    out = io.BytesIO()
    picture.filter(ImageFilter.GaussianBlur(8)).save(out, "JPEG", quality=90)
    return out.getvalue()
