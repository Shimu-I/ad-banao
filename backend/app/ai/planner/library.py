"""What the library of ready backgrounds should hold: its themes, and the prompt and tags of each picture (P5-14).

The prompts ask for light, texture, colour and blur only. Objects such as lanterns are drawn by the app (P6-11, SHAPES).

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
from app.rendering.shapes import Shape

Phrase = tuple[str, tuple[str, ...]]
"""Words for the painter, and the tags of a picture made with them."""

MOTIFS: dict[str, Phrase] = {
    "clean_minimal": ("an even bright glow and soft shadows", ("minimal", "clean", "studio", "bright", "modern")),
    "bold_pop": ("strong flat colours in broad areas", ("bold", "bright", "pop", "colourful")),
    "warm_traditional": (
        "a rough clay and jute texture in warm light",
        ("warm", "traditional", "clay", "jute", "rustic"),
    ),
    "luxury_dark": ("deep shadows with a fine gold sheen", ("luxury", "elegant", "dark", "gold", "premium")),
    "festive": ("a warm golden glow with soft sparkle", ("festive", "celebration", "party", "sparkle")),
    "natural": ("dappled morning sun in fresh tones", ("natural", "nature", "green", "fresh", "organic")),
    "playful": ("soft pastel areas that flow together", ("playful", "pastel", "fun", "cheerful")),
    "eid": ("a calm evening glow with soft sparkle", ("eid", "festive", "evening", "sparkle")),
    "pohela_boishakh": (
        "a handmade paper texture in bright morning light",
        ("festive", "folk", "traditional", "craft"),
    ),
    "victory_day": ("the first light of a clear winter morning", ("victory", "sunrise", "morning", "green", "red")),
    "winter": ("cool morning mist with pale light", ("winter", "mist", "cold", "dew")),
    "wedding": ("a warm amber glow on a silky texture", ("wedding", "silk", "glow", "warm")),
    "back_to_school": ("a smooth matt texture in clear daylight", ("school", "study", "daylight")),
}
"""The light and texture of a look or an occasion, by its id in the playbook."""

SHAPES: dict[str, tuple[Shape, ...]] = {
    "clean_minimal": (),
    "bold_pop": (),
    "warm_traditional": (Shape.GARLANDS,),
    "luxury_dark": (),
    "festive": (Shape.GARLANDS,),
    "natural": (Shape.LEAVES,),
    "playful": (Shape.CONFETTI,),
    "eid": (Shape.LANTERNS, Shape.MOON),
    "pohela_boishakh": (Shape.FLOWERS,),
    "victory_day": (Shape.FLOWERS,),
    "winter": (Shape.FLOWERS,),
    "wedding": (Shape.GARLANDS, Shape.CANDLES),
    "back_to_school": (Shape.PENCILS,),
}
"""The objects the app draws for a look or an occasion, the most important one first; empty for none."""

_SETTINGS: tuple[Phrase, ...] = (
    ("soft daylight on smooth plaster", ("plaster", "daylight")),
    ("fine pale wood grain, blurred", ("wood", "wooden", "grain")),
    ("smooth paper texture in soft layers", ("paper", "layers")),
    ("flowing folds of fabric", ("fabric", "cloth", "silk")),
    ("gentle bokeh far behind", ("bokeh", "lights", "glow")),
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


def shapes_for(palette: str, occasion: str | None) -> tuple[Shape, ...]:
    """The objects drawn on an ad: those of its occasion, else those of its look; none for a brand's own colours."""
    return SHAPES[occasion] if occasion else SHAPES.get(palette, ())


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
