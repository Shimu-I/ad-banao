"""What the library of ready backgrounds should hold: its themes, and the prompt and tags of each picture (P5-14).

There is one theme for every look and one for every occasion of the playbook. An occasion needs no picture per look,
because its own colours are the background of its ads whatever the look is.
"""

from dataclasses import dataclass
from functools import lru_cache

from app.ai.planner.backdrop import CALM_AND_EMPTY, colours_in_words
from app.ai.planner.options import FESTIVE_LOOK
from app.ai.playbook.loader import load_playbook
from app.domain.backdrops import ColourFamily, colour_family
from app.domain.palette import Palette, derive_palette, from_hex

Phrase = tuple[str, tuple[str, ...]]
"""Words for the painter, and the tags of a picture made with them."""

MOTIFS: dict[str, Phrase] = {
    "clean_minimal": ("a tidy bright studio with soft shadows", ("minimal", "clean", "studio", "bright", "modern")),
    "bold_pop": ("large simple shapes in strong flat colours", ("bold", "bright", "pop", "colourful", "geometric")),
    "warm_traditional": ("clay, jute and block print patterns", ("warm", "traditional", "clay", "jute", "rustic")),
    "luxury_dark": ("deep shadows with fine gold accents", ("luxury", "elegant", "dark", "gold", "premium")),
    "festive": ("fairy lights and small paper garlands", ("festive", "celebration", "garlands", "party")),
    "natural": ("green leaves and dappled morning sun", ("natural", "nature", "leaves", "green", "fresh", "organic")),
    "playful": ("round pastel shapes and confetti", ("playful", "pastel", "confetti", "fun", "cheerful")),
    "eid": ("hanging lanterns and a thin crescent moon", ("eid", "festive", "lanterns", "moon", "crescent")),
    "pohela_boishakh": ("folk art flowers and paper craft", ("festive", "folk", "flowers", "traditional", "craft")),
    "victory_day": ("a green winter field under a red morning sky", ("victory", "field", "sunrise", "green", "red")),
    "winter": ("morning mist and dewy mustard flowers", ("winter", "mist", "cold", "dew", "flowers")),
    "wedding": ("marigold garlands and warm candles", ("wedding", "marigold", "garlands", "candles", "flowers")),
    "back_to_school": ("a desk edge with pencils far behind", ("school", "desk", "pencils", "study")),
}
"""What a picture of a look or an occasion shows, by its id in the playbook."""

_SETTINGS: tuple[Phrase, ...] = (
    ("soft daylight on a smooth plaster wall", ("wall", "plaster", "daylight")),
    ("a wooden table in front of a blurred room", ("wood", "wooden", "table")),
    ("smooth paper in layers", ("paper", "layers", "shapes")),
    ("flowing folds of fabric", ("fabric", "cloth", "silk")),
    ("gentle bokeh lights far behind", ("bokeh", "lights", "glow")),
    ("a watercolour wash with fine brush strokes", ("watercolour", "watercolor", "wash")),
)
PER_THEME = len(_SETTINGS)
"""Pictures per theme. The three variants of an ad never share one, so it has to be more than three."""


@dataclass(frozen=True)
class Theme:
    """What some pictures of the library have in common: a look for any day, or an occasion.

    Attributes:
        look: The id of the look; None for an occasion.
        occasion: The id of the occasion; None for a look.
        palette: The colours of the ads it is for.
    """

    look: str | None
    occasion: str | None
    palette: Palette

    @property
    def dark(self) -> bool:
        """Whether the words on it are light."""
        return from_hex(self.palette.background).lightness < from_hex(self.palette.text).lightness

    @property
    def families(self) -> frozenset[ColourFamily]:
        """The colours of its ads that have a name of their own."""
        found = (colour_family(colour) for colour in (self.palette.background, self.palette.accent))
        return frozenset(family for family in found if family)


@lru_cache(maxsize=1)
def themes() -> tuple[Theme, ...]:
    """Every look and every occasion of the current playbook."""
    playbook = load_playbook()
    rules = playbook.palette_rules
    festive = next(look.swatches for look in playbook.looks if look.id == FESTIVE_LOOK)
    return (
        *(Theme(look.id, None, derive_palette(look.swatches, rules)) for look in playbook.looks),
        *(Theme(None, day.id, derive_palette(festive, rules, day.swatches)) for day in playbook.occasions),
    )


def library_prompt(theme: Theme, turn: int) -> str:
    """What the image model is asked to paint. Each of PER_THEME turns has another setting; then they start again."""
    motif, setting = _phrases(theme, turn)
    tone = "Deep and dark" if theme.dark else "Bright and light"
    return (
        f"{setting[0].capitalize()}, with {motif[0]}. Colours: {colours_in_words(theme.palette)}. "
        f"{tone} all over. "
        f"A smooth empty surface in the middle of the lower part. {CALM_AND_EMPTY}"
    )


def library_tags(theme: Theme, turn: int) -> tuple[str, ...]:
    """The words the picture of this turn is found by."""
    motif, setting = _phrases(theme, turn)
    return tuple(dict.fromkeys(motif[1] + setting[1]))


def _phrases(theme: Theme, turn: int) -> tuple[Phrase, Phrase]:
    return MOTIFS[theme.look or theme.occasion or FESTIVE_LOOK], _SETTINGS[turn % PER_THEME]
