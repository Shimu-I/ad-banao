"""Creative backgrounds painted by an AI image model: the moods and the prompt.

The AI only paints a scene with empty space. The product photo, the words and the price are always drawn by our own
renderer on top, so the AI never changes the product and never writes text onto the ad.
The call to the model is in app.providers.backgrounds, the daily allowance per person in app.services.quotas.
"""

import re

# key -> (label shown to the user, what the scene looks like)
MOODS: dict[str, tuple[str, str]] = {
    "festive": ("Festive", "warm festive celebration scene, soft golden lights, lanterns and gentle bokeh"),
    "minimal": ("Minimal studio", "clean minimal photo studio backdrop, soft light, subtle shadow on a smooth surface"),
    "nature": ("Fresh nature", "fresh green leaves and soft morning sunlight, natural and calm"),
    "luxury": ("Luxury", "elegant dark luxury backdrop, deep tones with fine gold accents and soft glow"),
    "summer": ("Summer sale", "bright cheerful summer scene, sunny colours, light and playful shapes"),
    "watercolour": ("Watercolour", "soft watercolour wash with gentle brush strokes and pastel colours"),
}

STORED_PREFIX = "ai:"
"""Before the storage key of a background that is a stored picture, painted by an AI or drawn by the app."""
KEY_PATTERN = re.compile(r"^ai:backgrounds/[0-9a-f]{64}\.(jpg|png|webp)$")
_NO_TEXT = (
    "wide empty background with lots of empty space in the middle, "
    "no text, no letters, no logos, no people, no products"
)


class AiBackgroundError(Exception):
    """Something went wrong that the person can be told in plain words."""


def build_prompt(mood: str, product_name: str = "") -> str:
    """Build the image prompt for a mood, with a short hint from the product name and a no-text rule."""
    if mood not in MOODS:
        raise AiBackgroundError("Choose one of the listed moods.")
    # the product name only hints at the colours and feel; keep it short and plain
    hint = re.sub(r"[^\w\s-]", " ", product_name, flags=re.UNICODE).strip()[:50]
    style = MOODS[mood][1]
    return f"{style}. {_NO_TEXT}." + (f" Mood suited to selling: {hint}." if hint else "")
