"""What the renderer measures of the words on an ad, for the readability rules (P6-02)."""

from dataclasses import dataclass
from typing import Any

from app.domain.catalog import AdSize
from app.domain.product_look import ProductLook

EXTRA = "extra text "
"""How an added text is called in the findings; its number follows."""
_MAX_EXTRAS = 6  # the renderer draws no more
_EDGE_OF_SHAPE = 0.08  # of its height; a reader takes the edge of a button for a letter


def drawn_extras(layout: object) -> list[dict[str, Any]]:
    """The added texts of a layout that are drawn, in the order the renderer counts them."""
    extras = (layout.get("extras") or []) if isinstance(layout, dict) else []
    return [one for one in extras[:_MAX_EXTRAS] if _is_drawn(one)]


def _is_drawn(extra: object) -> bool:
    if not isinstance(extra, dict) or extra.get("hidden") is True:
        return False
    return isinstance(extra.get("text"), str) and bool(extra["text"].strip())


@dataclass(frozen=True)
class Area:
    """A part of the picture, in percent of its width and height."""

    left: float
    top: float
    right: float
    bottom: float

    @property
    def share(self) -> float:
        """How much of the picture it takes, in percent."""
        return max(self.right - self.left, 0) * max(self.bottom - self.top, 0) / 100

    def common(self, other: "Area") -> "Area":
        """The part that both cover; its share is 0 when they do not meet."""
        return Area(
            max(self.left, other.left),
            max(self.top, other.top),
            min(self.right, other.right),
            min(self.bottom, other.bottom),
        )

    def holds(self, other: "Area", slack: float) -> bool:
        """Whether the other lies inside, or sticks out by no more than the slack (in percent of the picture)."""
        return (
            other.left >= self.left - slack
            and other.top >= self.top - slack
            and other.right <= self.right + slack
            and other.bottom <= self.bottom + slack
        )


@dataclass(frozen=True)
class TextSpot:
    """One piece with words as it was drawn.

    Attributes:
        piece: headline, tagline, price, button, badge, contact, or "extra text 1", ...
        box: The space the words take.
        pixels: The size of its largest letters in the finished picture, after they were made to fit.
        bold: Whether those letters are bold.
        contrast: The lowest contrast of the words with what is behind them (WCAG).
        unevenness: How much the brightness behind them varies: 0 for one colour, 0.5 for black and white stripes.
        on_shape: Whether they stand on a shape of their own, such as a button.
        better_ink: Black or white, whichever can be read better there.
        better_contrast: The contrast that colour would have.
        at: The place of the piece in the layout, in percent from the left and the top.
        main: The space of its largest words when smaller ones stand beside them, as the old price does.
    """

    piece: str
    box: Area
    pixels: float
    bold: bool
    contrast: float
    unevenness: float
    on_shape: bool
    better_ink: str = ""
    better_contrast: float = 0.0
    at: tuple[float, float] | None = None
    main: Area | None = None

    @property
    def reading(self) -> Area:
        """Where to read the words back: without a struck-through price, and without the edge of their shape."""
        box = self.main or self.box
        trim = (box.bottom - box.top) * _EDGE_OF_SHAPE if self.on_shape else 0.0
        return Area(box.left, box.top + trim, box.right, box.bottom - trim)


@dataclass(frozen=True)
class MeasuredAd:
    """One drawn ad.

    Attributes:
        size: Its format.
        texts: Every piece with words that is shown.
        product: Where the product is seen; None when it is hidden.
        safe: The part that the platform neither covers nor cuts.
        look: The product next to the seller's photo; None when the ad shows no photo of it.
    """

    size: AdSize
    texts: tuple[TextSpot, ...]
    product: Area | None
    safe: Area
    look: ProductLook | None = None
