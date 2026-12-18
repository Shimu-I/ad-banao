"""The pictures a user can choose to put behind an ad. The same four are offered on the create page.

The key is what a saved ad stores. The files are watercolor backgrounds supplied by the team, scaled to 1400 px.
"""

from pathlib import Path

DIR = Path(__file__).parent / "backgrounds"

# key -> label shown to the user
BACKGROUNDS: dict[str, str] = {
    "autumn-leaves": "Autumn leaves",
    "teal-wash": "Teal wash",
    "tricolour-brush": "Tricolour brush",
    "green-yellow": "Green and yellow",
}


def load_background(key: str) -> bytes:
    """The picture's bytes. Raises KeyError for a key that is not on the list (so a path can never be injected)."""
    if key not in BACKGROUNDS:
        raise KeyError(key)
    return (DIR / f"{key}.jpg").read_bytes()
