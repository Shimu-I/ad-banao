"""Creative backgrounds painted by an AI image model: the moods, the prompt and the daily allowance per person.

The AI only paints a scene with empty space. The product photo, the words and the price are always drawn by our own
renderer on top, so the AI never changes the product and never writes text onto the ad.
The call to the model is in app.providers.backgrounds.
"""

import re
from datetime import date

# key -> (label shown to the user, what the scene looks like)
MOODS: dict[str, tuple[str, str]] = {
    "festive": ("Festive", "warm festive celebration scene, soft golden lights, lanterns and gentle bokeh"),
    "minimal": ("Minimal studio", "clean minimal photo studio backdrop, soft light, subtle shadow on a smooth surface"),
    "nature": ("Fresh nature", "fresh green leaves and soft morning sunlight, natural and calm"),
    "luxury": ("Luxury", "elegant dark luxury backdrop, deep tones with fine gold accents and soft glow"),
    "summer": ("Summer sale", "bright cheerful summer scene, sunny colours, light and playful shapes"),
    "watercolour": ("Watercolour", "soft watercolour wash with gentle brush strokes and pastel colours"),
}

KEY_PATTERN = re.compile(r"^ai:backgrounds/[0-9a-f]{64}\.(jpg|png|webp)$")
_NO_TEXT = (
    "wide empty background with lots of empty space in the middle, "
    "no text, no letters, no logos, no people, no products"
)

# how many each person made today (this process only: enough for one small server)
_used: dict[tuple[int, str], int] = {}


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


def take_turn(user_id: int, limit: int) -> None:
    """Count one generation for this person today, or refuse if they used all of today's."""
    today = date.today().isoformat()
    for k in [k for k in _used if k[1] != today]:
        del _used[k]
    used = _used.get((user_id, today), 0)
    if used >= limit:
        raise AiBackgroundError(f"You have made {limit} AI backgrounds today. Please try again tomorrow.")
    _used[(user_id, today)] = used + 1


def give_back(user_id: int) -> None:
    """A try that failed does not count."""
    key = (user_id, date.today().isoformat())
    if _used.get(key):
        _used[key] -= 1
