"""What comparing the product in a finished picture with the seller's photo gave (P6-08)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ProductLook:
    """The product in the picture, looked at in small squares.

    Attributes:
        squares: How many squares the product fills.
        compared: How many of them nothing covers, so that they could be compared.
        different: How many of those do not look like the photo.
        largest: The largest difference of a square's colour, from 0 to 255.
        has_picture: False when the finished picture is missing or cannot be read.
        is_outdated: Whether an older version of the renderer drew it, which may have put the product elsewhere.
    """

    squares: int = 0
    compared: int = 0
    different: int = 0
    largest: int = 0
    has_picture: bool = True
    is_outdated: bool = False
