"""Creative backgrounds painted by an AI image model: the moods and the prompt.

The AI only paints a scene with empty space. The product photo, the words and the price are always drawn by our own
renderer on top, so the AI never changes the product and never writes text onto the ad.
The call to the model is in app.providers.backgrounds, the daily allowance per person in app.services.quotas.
"""

import re

from app.domain.sentences import SaidError, say

# key -> (label shown to the user, its light, texture and colours; objects come out malformed, so none is named)
MOODS: dict[str, tuple[str, str]] = {
    "festive": ("Festive", "warm festive glow, soft golden light and gentle bokeh"),
    "minimal": ("Minimal studio", "clean minimal backdrop, soft light, subtle shadow on a smooth surface"),
    "nature": ("Fresh nature", "fresh green tones and soft dappled morning sunlight, natural and calm"),
    "luxury": ("Luxury", "elegant dark luxury backdrop, deep tones with a fine gold sheen and soft glow"),
    "summer": ("Summer sale", "bright cheerful summer light, sunny colours that flow softly together"),
    "watercolour": ("Watercolour", "soft watercolour wash with gentle brush strokes and pastel colours"),
}

STORED_PREFIX = "ai:"
"""Before the storage key of a background that is a stored picture, painted by an AI or drawn by the app."""
KEY_PATTERN = re.compile(r"^ai:backgrounds/[0-9a-f]{64}\.(jpg|png|webp)$")
_OBJECTS = (
    "animal|apple|balloon|banner|basket|bed|bell|bicycle|bird|boat|book|bottle|bowl|box|branch|building|bulb|"
    "bunting|butterfly|cake|camera|candle|car|carpet|chair|chalkboard|child|children|city|clock|cloud|confetti|"
    "counter|cow|crescent|crowd|cup|curtain|cushion|desk|dish|dog|door|drum|elephant|face|fence|field|firework|"
    "fish|flag|flower|food|forest|fruit|furniture|garden|garland|gift|girl|glass|grass|hand|hill|horse|house|"
    "instrument|jar|jug|kite|lamp|lantern|laptop|leaf|leaves|lemon|lotus|man|market|marigold|mask|men|monument|"
    "moon|mosque|mountain|notebook|object|ornament|palm|pen|pencil|people|person|petal|phone|pillow|plant|plate|"
    "pot|product|ribbon|river|road|rocket|rose|rug|ruler|sari|sea|shelf|shelves|shop|sofa|spice|star|statue|stool|"
    "street|string light|sunflower|table|temple|tent|tiger|toy|tray|tree|truck|umbrella|vase|vegetable|village|"
    "vine|window|woman|women|wreath"
)
_OBJECT = re.compile(rf"\b(?:{_OBJECTS})(?:s|es)?\b", re.IGNORECASE)
_COLOUR = re.compile(r"\b(?:apple|forest|leaf|lemon|rose|sea)[ -](?:gold|green|pink|red|yellow)\b", re.IGNORECASE)
_NO_TEXT = (
    "wide empty background with lots of empty space in the middle, "
    "no text, no letters, no logos, no people, no products"
)


class AiBackgroundError(SaidError):
    """Something went wrong that the person can be told in plain words."""


def names_object(prompt: str) -> bool:
    """Whether a prompt names a thing, a being or a place that an image model might draw badly.

    The list has the usual ones and cannot have all; a painting is looked at as well (app.providers.vision).
    """
    return bool(_OBJECT.search(_COLOUR.sub("", prompt)))


def build_prompt(mood: str) -> str:
    """Build the image prompt for a mood. The product is not named: the painter would try to paint it."""
    if mood not in MOODS:
        raise AiBackgroundError(say("ad.unknown_mood"))
    return f"{MOODS[mood][1]}. {_NO_TEXT}."
