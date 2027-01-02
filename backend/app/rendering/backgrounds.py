"""The pictures a user can choose to put behind an ad. The same four are offered on the create page.

The key is what a saved ad stores. The files are watercolor backgrounds supplied by the team, scaled to 1400 px.
"""

from pathlib import Path

from app.domain.backdrops import ColourFamily, LibraryPicture

DIR = Path(__file__).parent / "backgrounds"

# key -> label shown to the user
BACKGROUNDS: dict[str, str] = {
    "autumn-leaves": "Autumn leaves",
    "teal-wash": "Teal wash",
    "tricolour-brush": "Tricolour brush",
    "green-yellow": "Green and yellow",
}


_WARM, _GREEN = ColourFamily.WARM, ColourFamily.GREEN
LIBRARY: tuple[LibraryPicture, ...] = (
    LibraryPicture(
        "autumn-leaves",
        dark=False,
        families=frozenset({_WARM}),
        looks=("warm_traditional",),
        tags=("autumn", "branches", "floral", "flowers", "leaves", "watercolour", "watercolor", "warm", "nature"),
    ),
    LibraryPicture(
        "green-yellow",
        dark=False,
        families=frozenset({_GREEN}),
        looks=("natural",),
        tags=("fresh", "green", "natural", "nature", "organic", "watercolour", "watercolor", "leaves"),
    ),
    LibraryPicture(
        "teal-wash",
        dark=False,
        families=frozenset({_GREEN, _WARM}),
        looks=("playful",),
        tags=("fresh", "pastel", "playful", "teal", "wash", "water", "watercolour", "watercolor"),
    ),
)
"""The pictures the app may choose by itself, with what they suit. "tricolour-brush" is left out on purpose: its
saffron, white and green look like the flag of India, so only a person should put it on an ad."""


def load_background(key: str) -> bytes:
    """The picture's bytes. Raises KeyError for a key that is not on the list (so a path can never be injected)."""
    if key not in BACKGROUNDS:
        raise KeyError(key)
    return (DIR / f"{key}.jpg").read_bytes()
