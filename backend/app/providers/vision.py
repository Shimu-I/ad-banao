"""Ask Gemini whether an uploaded photo is suitable for a public ad (no adult or disturbing content).

Only this module talks to the network for photos. The photo is shrunk to a small copy before it is sent,
and nothing is kept by us. If the check cannot run (no key, free limit reached, network problem) the answer is
"failed" or "off", and the upload carries on with a note that the photo was not checked.
"""

import base64
import io
import json
import logging
import re
from http import HTTPStatus

from PIL import Image

from app.core.config import AiSettings, Settings

logger = logging.getLogger(__name__)

OK, BLOCKED, FAILED, OFF = "ok", "blocked", "failed", "off"

PROMPT = (
    "You are a content safety reviewer for a small-business advertising tool. "
    "Look at the image and answer with JSON only: "
    '{"adult": true|false, "violent_or_disturbing": true|false, "hateful_symbols": true|false}. '
    "adult = nudity, sexual content or sexually suggestive imagery. "
    "violent_or_disturbing = gore, serious injury, weapons "
    "pointed at people, self-harm or other upsetting imagery. "
    "hateful_symbols = hate symbols or slurs written in the picture. "
    "Normal products, food, clothes (including swimwear in a catalogue style), people and places are all false."
)
MAX_SIDE = 768


def _shrink(data: bytes) -> bytes:
    with Image.open(io.BytesIO(data)) as source:
        source.draft("RGB", (MAX_SIDE * 2, MAX_SIDE * 2))
        im = source.convert("RGB")
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=80)
    return out.getvalue()


def parse_verdict(raw: str) -> str:
    """OK or BLOCKED from the model's JSON. Anything unreadable is FAILED, never a silent pass."""
    text = re.sub(r"(?:^```(?:json)?)|(?:```$)", "", raw.strip(), flags=re.M).strip()
    try:
        data = json.loads(text)
    except ValueError:
        return FAILED
    if not isinstance(data, dict) or not {"adult", "violent_or_disturbing"} <= data.keys():
        return FAILED
    return BLOCKED if any(data.get(k) is True for k in ("adult", "violent_or_disturbing", "hateful_symbols")) else OK


def judge_photo(settings: Settings | AiSettings, data: bytes) -> str:
    """OK, BLOCKED, FAILED (could not check) or OFF (no Gemini key); settings may be the app's or their ai group."""
    ai = settings.ai if isinstance(settings, Settings) else settings
    if not ai.gemini_api_key:
        return OFF
    try:
        import httpx

        small = _shrink(data)
        body = {
            "contents": [
                {
                    "parts": [
                        {"text": PROMPT},
                        {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(small).decode()}},
                    ]
                }
            ],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
        }
        response = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{ai.gemini_model}:generateContent",
            headers={"x-goog-api-key": ai.gemini_api_key},
            json=body,
            timeout=20.0,
        )
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            logger.warning("photo check: Gemini returned %s", response.status_code)
            return FAILED
        reply = response.json()
        if (reply.get("promptFeedback") or {}).get("blockReason"):
            return BLOCKED  # Gemini's own safety filter refused to look at the picture
        candidate = (reply.get("candidates") or [{}])[0]
        if candidate.get("finishReason") in ("SAFETY", "PROHIBITED_CONTENT", "IMAGE_SAFETY"):
            return BLOCKED
        return parse_verdict(candidate["content"]["parts"][0]["text"])
    except Exception as exc:  # network, bad image, unexpected reply: the upload is not stopped by a broken checker
        logger.warning("photo check could not run: %s", type(exc).__name__)
        return FAILED
