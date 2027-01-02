"""Which library picture fits behind an ad: by its tone, its colours, the occasion and the style."""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from enum import StrEnum

from app.domain.palette import from_hex

LOOK_VERSION = 2
"""Which questions an AI answers about a painting before ads may use it. Raise it when more is asked: the nightly job
then looks at the older pictures of the library again. 1 was writing only, 2 is also objects, people and flags."""

_COLOURED = 0.04  # below this chroma a colour is a grey or a tint and goes with everything
_FAMILY_ENDS = ((115.0, "warm"), (215.0, "green"), (330.0, "cool"), (360.0, "warm"))  # degrees of hue in OKLCH
_SAME_BITS = 8  # of the 128 of a fingerprint that may differ
_OCCASION, _STYLE = 3, 2  # what a match is worth; a shared word is worth 1


class ColourFamily(StrEnum):
    """Colours that go together."""

    WARM = "warm"  # pink, red, orange, yellow
    GREEN = "green"  # green, teal
    COOL = "cool"  # blue, purple


@dataclass(frozen=True)
class LibraryPicture:
    """A ready background and what it suits.

    Attributes:
        key: What an ad stores to name it.
        dark: Whether it needs light words.
        families: The colours that are in it.
        looks: The looks of the playbook it suits.
        occasions: The occasions it shows; empty for a picture for any day.
        tags: Single words in small letters that describe it.
    """

    key: str
    dark: bool
    families: frozenset[ColourFamily]
    looks: tuple[str, ...] = ()
    occasions: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class PictureFacts:
    """What was measured in a picture.

    Attributes:
        dark: Whether it needs light words; None when it is in between and suits neither.
        strong_families: Colours that fill a large part of it.
        fingerprint: 32 hex digits; those of similar shapes differ in few bits.
    """

    dark: bool | None
    strong_families: frozenset[ColourFamily]
    fingerprint: str


@dataclass(frozen=True)
class WantedBackdrop:
    """What an ad needs behind it.

    Attributes:
        look: The look of its palette; empty for a brand's own colours.
        occasion: Its occasion, if it has one.
        dark: Whether its words are light.
        families: The colours it uses.
        words: The planner's tags as single words in small letters.
    """

    look: str
    occasion: str | None
    dark: bool
    families: frozenset[ColourFamily]
    words: frozenset[str]


def colour_family(colour: str) -> ColourFamily | None:
    """The family of a #rrggbb colour; None for a grey or a faint tint."""
    found = from_hex(colour)
    if found.chroma < _COLOURED:
        return None
    return ColourFamily(next(name for end, name in _FAMILY_ENDS if found.hue < end))


def is_as_asked(facts: PictureFacts, *, dark: bool, families: Collection[ColourFamily]) -> bool:
    """Whether a painted picture has the tone, and no strong colour, other than the painter was asked for."""
    return facts.dark is dark and facts.strong_families <= set(families)


def alike(one: str, other: str) -> bool:
    """Whether two fingerprints are those of the same picture, perhaps in another size or quality."""
    return (int(one, 16) ^ int(other, 16)).bit_count() <= _SAME_BITS


def best_match(
    pictures: Iterable[LibraryPicture], wanted: WantedBackdrop, taken: Collection[str] = ()
) -> LibraryPicture | None:
    """The picture that fits best, the first of equals; None when none is good enough.

    A picture must have the ad's tone and all its colours, show its occasion if it has one, and share its look, its
    occasion or a word with it: the right colour alone says little.

    Args:
        pictures: The library.
        wanted: What the ad needs.
        taken: Keys of pictures that other variants already use.
    """
    scored = [(_score(one, wanted), one) for one in pictures if one.key not in taken and _suits(one, wanted)]
    points, best = max(scored, key=lambda pair: pair[0], default=(0, None))
    return best if points > 0 else None


def _suits(picture: LibraryPicture, wanted: WantedBackdrop) -> bool:
    right_day = wanted.occasion in picture.occasions if wanted.occasion else not picture.occasions
    return right_day and picture.dark == wanted.dark and wanted.families <= picture.families


def _score(picture: LibraryPicture, wanted: WantedBackdrop) -> int:
    return (
        _OCCASION * (wanted.occasion in picture.occasions)
        + _STYLE * (wanted.look in picture.looks)
        + len(wanted.words.intersection(picture.tags))
    )
