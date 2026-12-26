"""What the renderer gives back: the picture, and what it could not draw."""

from dataclasses import dataclass
from enum import StrEnum


class WarningCode(StrEnum):
    """The parts of an ad that can turn out unreadable."""

    BACKGROUND_UNREADABLE = "background_unreadable"
    PHOTO_UNREADABLE = "photo_unreadable"
    LOGO_UNREADABLE = "logo_unreadable"


@dataclass(frozen=True)
class RenderWarning:
    """Something that is missing from the picture although the scene asked for it.

    Attributes:
        code: Which part.
        message: What happened instead, in plain words.
    """

    code: WarningCode
    message: str


@dataclass(frozen=True)
class RenderResult:
    """A finished ad.

    Attributes:
        png: The picture as PNG bytes.
        warnings: What could not be drawn; empty when everything was.
    """

    png: bytes
    warnings: tuple[RenderWarning, ...] = ()
