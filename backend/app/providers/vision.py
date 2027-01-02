"""Ask an AI whether an uploaded photo is suitable for a public ad (no adult or disturbing content).

The services in AI_VISION_CHAIN that have a key are asked in turn. The photo is shrunk to a small copy before it is
sent, and nothing is kept by us. If the check cannot run (no key, free limit reached, network problem) the answer is
"failed" or "off", and the upload carries on, with a note that the photo was not checked when the check failed.
"""

import base64
import io
import logging

from PIL import Image
from pydantic import ValidationError

from app.ai.router import AiRequest, AiRouter, AiTask, VisionProvider
from app.ai.schemas import PhotoVerdict, TextVerdict
from app.core.config import AiSettings, Settings, chain_names
from app.domain.catalog import CopySource
from app.domain.generation import ProviderError, json_object
from app.providers.llm import CloudflareProvider, _post_json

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
PAINTING_PROMPT = (
    "Look closely at this picture, also at its edges and its background. It should be an empty background of light, "
    "texture, colour and blur. Answer with JSON only: "
    '{"text": true|false, "objects": true|false, "people": true|false, "flags": true|false}. '
    "text = words, letters, numbers, signs that look like writing in any script, a signature, a logo or a watermark. "
    "objects = things, plants, animals or buildings that can be recognised, or that look bent, broken or malformed; "
    "a plain surface, folds of cloth, paper, wood grain, brush strokes and blurred spots of light are no objects. "
    "people = a person, a face, a hand or another part of a body. "
    "flags = a flag, or an area of colours that looks like one. "
    "Answer true when you are not sure."
)
MAX_SIDE = 768
_REFUSALS = ("SAFETY", "PROHIBITED_CONTENT", "IMAGE_SAFETY")
# Gemini's own safety filter would not look at the picture: the same answer as a picture that must be blocked.
_REFUSED = PhotoVerdict(adult=True, violent_or_disturbing=True).model_dump_json()


def shrink(data: bytes) -> bytes:
    """A small JPEG of the picture, the only copy that leaves the server.

    Raises:
        OSError: Pillow cannot read the picture.
    """
    with Image.open(io.BytesIO(data)) as source:
        source.draft("RGB", (MAX_SIDE * 2, MAX_SIDE * 2))
        im = source.convert("RGB")
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=80)
    return out.getvalue()


def _verdict(seen: PhotoVerdict) -> str:
    return BLOCKED if seen.adult or seen.violent_or_disturbing or seen.hateful_symbols else OK


def parse_verdict(raw: str) -> str:
    """OK or BLOCKED from the model's JSON. Anything unreadable is FAILED, never a silent pass."""
    try:
        return _verdict(PhotoVerdict.model_validate(json_object(raw)))
    except (ProviderError, ValidationError):
        return FAILED


class GeminiPhotoChecker:
    """Google Gemini, asked about one picture."""

    name: str = CopySource.GEMINI

    def __init__(self, api_key: str, model: str) -> None:
        """Keep the key and the model name."""
        self.api_key, self.model = api_key, model

    def complete_with_image(self, prompt: str, image: bytes) -> str:
        """Return Gemini's reply text about this JPEG, or raise ProviderError."""
        picture = {"mimeType": "image/jpeg", "data": base64.b64encode(image).decode()}
        reply = _post_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            headers={"x-goog-api-key": self.api_key},
            body={
                "contents": [{"parts": [{"text": prompt}, {"inlineData": picture}]}],
                "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
            },
            timeout=20.0,
        )
        candidate = (reply.get("candidates") or [{}])[0]
        if (reply.get("promptFeedback") or {}).get("blockReason") or candidate.get("finishReason") in _REFUSALS:
            return _REFUSED
        try:
            text: str = candidate["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("the reply had no text") from exc
        return text


def photo_checkers(settings: Settings | AiSettings) -> list[VisionProvider]:
    """The services that can check a photo and have a key, in the order they are tried; none in an AI_FAKE run."""
    ai = settings.ai if isinstance(settings, Settings) else settings
    if getattr(ai, "fake", False):  # an object with only the Gemini fields counts as not fake
        return []
    found: list[VisionProvider] = []
    for name in chain_names(getattr(ai, "vision_chain", "gemini")):
        if name == CopySource.GEMINI and ai.gemini_api_key:
            found.append(GeminiPhotoChecker(ai.gemini_api_key, ai.gemini_model))
        if name == CopySource.CLOUDFLARE and ai.cloudflare_account_id and ai.cloudflare_api_token:
            found.append(
                CloudflareProvider(ai.cloudflare_account_id, ai.cloudflare_api_token, ai.cloudflare_vision_model)
            )
    return found


def judge_photo(checkers: AiRouter | Settings | AiSettings, data: bytes) -> str:
    """Ask whether a photo is suitable: OK, BLOCKED, FAILED (could not check) or OFF (no service has a key).

    Args:
        checkers: The app's router, which keeps to budgets and remembers failures, or settings for a single check
            without them.
        data: The uploaded picture.
    """
    router = checkers if isinstance(checkers, AiRouter) else AiRouter({AiTask.VISION: photo_checkers(checkers)}, {})
    if not router.is_set_up(AiTask.VISION):
        return OFF
    try:
        return _verdict(router.run(AiTask.VISION, AiRequest(PROMPT, shrink(data)), PhotoVerdict).value)
    except ProviderError as exc:
        logger.warning("photo check could not run: %s", exc)
        return FAILED
    except Exception as exc:  # bad image, unexpected reply: the upload is not stopped by a broken checker
        logger.warning("photo check could not run: %s", type(exc).__name__)
        return FAILED


def shows_unwanted(router: AiRouter, data: bytes) -> bool | None:
    """Whether a painted background shows writing, an object, a person or a flag (P6-11); one call for all of them.

    None when no AI could look or answered every question clearly.
    """
    try:
        seen = router.run(AiTask.VISION, AiRequest(PAINTING_PROMPT, shrink(data)), TextVerdict).value
    except (ProviderError, OSError) as exc:  # OSError: Pillow cannot read the picture
        logger.warning("nobody could look at a painted picture: %s", type(exc).__name__)
        return None
    return seen.text or seen.objects or seen.people or seen.flags
