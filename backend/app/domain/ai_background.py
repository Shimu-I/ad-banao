"""Creative backgrounds painted by an AI image model (Cloudflare Workers AI, FLUX).

The AI only paints a scene with empty space. The product photo, the words and the price are always drawn by our own
renderer on top, so the AI never changes the product and never writes text onto the ad.
"""

import base64
import re
from datetime import date
from http import HTTPStatus
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # TODO(P2-11): settings reach this code through the AI adapter instead
    from app.core.config import Settings


def get_settings() -> "Settings":
    """Load the settings only when needed, so the picture code never imports them at module level."""
    from app.core.config import (
        get_settings as load,  # imported when needed, so the picture code never needs the settings
    )

    return load()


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


def available() -> bool:
    """True when a Cloudflare account id and API token are configured."""
    s = get_settings()
    return bool(s.ai.cloudflare_account_id and s.ai.cloudflare_api_token)


def build_prompt(mood: str, product_name: str = "") -> str:
    """Build the image prompt for a mood, with a short hint from the product name and a no-text rule."""
    if mood not in MOODS:
        raise AiBackgroundError("Choose one of the listed moods.")
    # the product name only hints at the colours and feel; keep it short and plain
    hint = re.sub(r"[^\w\s-]", " ", product_name, flags=re.UNICODE).strip()[:50]
    style = MOODS[mood][1]
    return f"{style}. {_NO_TEXT}." + (f" Mood suited to selling: {hint}." if hint else "")


def take_turn(user_id: int) -> None:
    """Count one generation for this person today, or refuse if they used all of today's."""
    limit = get_settings().ai.background_daily_limit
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


def generate(prompt: str) -> bytes:
    """Ask Cloudflare for one picture and return its bytes."""
    try:
        import httpx
    except ImportError as exc:
        raise AiBackgroundError("AI backgrounds are not available on this server.") from exc
    s = get_settings()
    url = f"https://api.cloudflare.com/client/v4/accounts/{s.ai.cloudflare_account_id}/ai/run/{s.ai.cloudflare_image_model}"
    try:
        r = httpx.post(
            url,
            headers={"Authorization": f"Bearer {s.ai.cloudflare_api_token}"},
            json={"prompt": prompt, "steps": 6},
            timeout=60,
        )
    except httpx.HTTPError as exc:
        raise AiBackgroundError("The AI picture service did not answer. Please try again.") from exc
    if r.status_code in (401, 403):
        raise AiBackgroundError("The AI picture service refused the key. The site owner needs to check it.")
    if r.status_code == HTTPStatus.TOO_MANY_REQUESTS or (
        r.status_code >= HTTPStatus.BAD_REQUEST and "limit" in r.text.lower()
    ):
        raise AiBackgroundError("The free AI allowance for today is used up. Please try again tomorrow.")
    if r.status_code >= HTTPStatus.BAD_REQUEST:
        raise AiBackgroundError(f"The AI picture service could not make it (error {r.status_code}).")
    try:
        body = r.json()
        data = (body.get("result") or {}).get("image") or body.get("image")
        return base64.b64decode(data, validate=False)
    except Exception as exc:
        raise AiBackgroundError("The AI picture service sent something unexpected. Please try again.") from exc
