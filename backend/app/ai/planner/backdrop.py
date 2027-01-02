"""What a planned variant needs behind it: the wish for the library, and the prompt for the painter."""

from app.ai.planner.spec import BRAND_COLOURS, DesignSpec, PaletteRoles, Variant
from app.ai.playbook.loader import load_playbook
from app.ai.playbook.model import Box, Slot
from app.domain.backdrops import WantedBackdrop, colour_family
from app.domain.catalog import AdSize
from app.domain.palette import Palette, from_hex

_SAYS_NOTHING = frozenset({"and", "background", "backdrop", "calm", "empty", "plain", "simple", "soft", "the", "with"})
_THIRDS = (0.38, 0.62)  # where the left ends and the right starts
_WIDE = (AdSize.FB, AdSize.BANNER)  # only a band of the square painting is seen, so its height says nothing
_GREY = 0.04  # below this chroma a colour has no name of its own
_DARK, _DEEP, _PALE = 0.4, 0.55, 0.85  # lightness
_HUES = (
    (12, "pink"),
    (45, "red"),
    (80, "orange"),
    (115, "golden yellow"),
    (165, "green"),
    (215, "teal"),
    (290, "blue"),
    (330, "purple"),
    (360, "pink"),
)


CALM_AND_EMPTY = (
    "Calm and out of focus, with little detail, seen from the front. "
    "It is only light, texture and colour, without any objects: "
    "no text, no letters, no numbers, no logos, no people, no products."
)


def wanted_backdrop(plan: DesignSpec, number: int) -> WantedBackdrop:
    """What the library picture of a variant has to be like."""
    variant = plan.variants[number]
    colours = variant.palette_roles
    families = (colour_family(colour) for colour in (colours.background, colours.accent))
    words = {word for tag in variant.background.tags for word in tag.replace("-", " ").split()}
    return WantedBackdrop(
        look="" if variant.palette == BRAND_COLOURS else variant.palette,
        occasion=plan.occasion,
        dark=from_hex(colours.background).lightness < from_hex(colours.text).lightness,
        families=frozenset(family for family in families if family),
        words=frozenset(words - _SAYS_NOTHING),
    )


def painting_prompt(plan: DesignSpec, number: int) -> str:
    """What the image model is asked to paint: the planner's scene, the ad's colours, and room for the product.

    Colours are named in words, because a painter may write a code such as #1a2b3c into the picture.
    """
    variant = plan.variants[number]
    return (
        f"{variant.background.prompt.rstrip('. ')}. Colours: {colours_in_words(variant.palette_roles)}. "
        f"A smooth empty surface {_place(_photo_box(plan, variant), plan.size)}. {CALM_AND_EMPTY}"
    )


def colours_in_words(palette: Palette | PaletteRoles) -> str:
    """The colours of an ad for a painter, the background first."""
    return ", ".join(dict.fromkeys(_colour_name(one) for one in (palette.background, palette.surface, palette.accent)))


def _photo_box(plan: DesignSpec, variant: Variant) -> Box:
    archetypes = load_playbook(plan.playbook_version).archetypes
    return next(one for one in archetypes if one.id == variant.archetype_id).layouts[plan.size][Slot.PHOTO]


def _place(box: Box, size: AdSize) -> str:
    """Where the product will stand, in words an image model understands."""
    across, down = (box.x + box.w / 2) / 100, (box.y + box.h / 2) / 100
    side = "on the left" if across < _THIRDS[0] else "on the right" if across > _THIRDS[1] else "in the middle"
    if size in _WIDE or _THIRDS[0] <= down <= _THIRDS[1]:
        return side
    return f"{side}, in the {'upper' if down < _THIRDS[0] else 'lower'} part"


def _colour_name(colour: str) -> str:
    found = from_hex(colour)
    tone = "dark " if found.lightness < _DARK else "pale " if found.lightness > _PALE else ""
    if found.chroma < _GREY:
        return {"dark ": "near black", "pale ": "off-white"}.get(tone, "grey")
    name = next(name for end, name in _HUES if found.hue < end)
    if name == "pink" and found.lightness < _DEEP:  # nobody calls the red of a wedding card pink
        name = "crimson"
    return tone + name
