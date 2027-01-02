"""What an ad is made of: a size, a colour template and the words and numbers to place.

Pure data, no drawing. The renderer (app.rendering.render) turns it into a PNG. The layouts are
percentages of the picture, so every size uses the same few rules. They match the editor preview
on the create page.
"""

from dataclasses import dataclass
from typing import Any

from app.domain.catalog import AdSize, Template

RENDERER_VERSION = 4
"""Kept with every ad version. Raise it when the same scene would be drawn differently (the golden pictures change);
test_version_numbers.py fails until it is raised."""

# key -> (width, height, label)
SIZES: dict[str, tuple[int, int, str]] = {
    AdSize.FB: (1200, 630, "Facebook post"),
    AdSize.IG: (1080, 1080, "Instagram square"),
    AdSize.STORY: (1080, 1920, "Instagram story"),
    AdSize.BANNER: (1200, 300, "Banner"),
}

# name -> (background, text, accent)
TEMPLATES: dict[str, tuple[str, str, str]] = {
    Template.FOREST: ("#1d4a37", "#f6f0e4", "#8cc9a2"),
    Template.CREAM: ("#f6f0e4", "#12221b", "#1d4a37"),
    Template.SUNRISE: ("#f4c95d", "#3b2300", "#b4440e"),
    Template.MIDNIGHT: ("#101f2e", "#f3f6fa", "#6fb7ff"),
    Template.SAGE: ("#dcebe0", "#12221b", "#2f6b4f"),
}

# Each entry is (x%, y%, width%) of the picture; the photo is (x%, y%, width%, height%).
LAYOUTS: dict[str, dict[str, tuple[float, ...]]] = {
    AdSize.FB: {
        "photo": (0, 0, 44, 100),
        "logo": (50, 8),
        "headline": (50, 22, 46),
        "tagline": (50, 55, 46),
        "price": (50, 70),
        "button": (74, 74),
    },
    AdSize.IG: {
        "photo": (0, 0, 100, 56),
        "logo": (6, 4),
        "headline": (6, 60, 88),
        "tagline": (6, 75, 88),
        "price": (6, 85),
        "button": (62, 86),
    },
    AdSize.STORY: {
        "photo": (0, 0, 100, 50),
        "logo": (8, 3),
        "headline": (8, 54, 84),
        "tagline": (8, 69, 84),
        "price": (8, 80),
        "button": (8, 90),
    },
    AdSize.BANNER: {
        "photo": (0, 0, 24, 100),
        "logo": (27, 10),
        "headline": (27, 28, 42),
        "tagline": (27, 64, 42),
        "price": (74, 18),
        "button": (74, 60),
    },
}

# Font size of each piece, as a percent of the picture width.
FONT_PCT: dict[str, dict[str, float]] = {
    AdSize.FB: {"logo": 2.4, "headline": 4.2, "tagline": 2.4, "price": 3.4, "button": 2.2},
    AdSize.IG: {"logo": 3.4, "headline": 6.0, "tagline": 3.4, "price": 5.0, "button": 3.2},
    AdSize.STORY: {"logo": 4.0, "headline": 7.4, "tagline": 4.0, "price": 6.0, "button": 4.0},
    AdSize.BANNER: {"logo": 1.8, "headline": 3.0, "tagline": 1.8, "price": 3.0, "button": 1.8},
}


@dataclass
class AdScene:
    """Everything the renderer needs to draw one ad."""

    headline: str
    tagline: str
    cta: str
    price: str  # already formatted, for example "৳285"
    brand_name: str
    original_price: str = ""  # shown struck through when set
    unit: str = ""
    size: str = AdSize.FB
    template: str = Template.FOREST
    photo: bytes | None = None  # the user's original bytes; they are only cropped for display, never changed
    cutout: bytes | None = None  # the same photo without its background; shown in its place when there is one
    background: bytes | None = None  # an image used behind the whole ad instead of the plain template colour
    logo: bytes | None = None  # the brand's own logo; without one no brand tag is drawn
    layout: dict[str, Any] | None = None  # the user's own placement: see app.rendering.layout

    def __post_init__(self) -> None:
        """Refuse an unknown size or template."""
        if self.size not in SIZES:
            raise ValueError(f"unknown size {self.size!r}")
        if self.template not in TEMPLATES:
            raise ValueError(f"unknown template {self.template!r}")
