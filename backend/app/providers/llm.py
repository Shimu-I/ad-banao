"""Adapters for the free AI services. Only this module talks to the network.

The prompt, parsing, fact checking and fallback live in app.domain.generation, which
knows nothing about Gemini, Groq or HTTP, so it can be tested with fake providers.
"""

import json
from http import HTTPStatus
from typing import Any

from app.core.config import AiSettings, Settings
from app.domain.catalog import CopySource
from app.domain.generation import Provider, ProviderError


def _post_json(url: str, *, headers: dict[str, str], body: dict[str, Any], timeout: float = 30.0) -> dict[str, Any]:
    try:
        import httpx
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise ProviderError("the httpx package is not installed") from exc
    try:
        response = httpx.post(url, headers=headers, json=body, timeout=timeout)
    except httpx.HTTPError as exc:
        raise ProviderError(f"network problem ({type(exc).__name__})") from exc
    if response.status_code == HTTPStatus.TOO_MANY_REQUESTS:
        raise ProviderError("rate limit reached")
    if response.status_code in (401, 403):
        raise ProviderError("the API key was rejected")
    if response.status_code >= HTTPStatus.BAD_REQUEST:
        raise ProviderError(f"the service returned {response.status_code}")
    try:
        payload: dict[str, Any] = response.json()
    except ValueError as exc:
        raise ProviderError("the service returned something that is not JSON") from exc
    return payload


class GeminiProvider:
    """Google Gemini, called through its REST API with JSON output."""

    name: str = CopySource.GEMINI

    def __init__(self, api_key: str, model: str) -> None:
        """Keep the key and the model name."""
        self.api_key, self.model = api_key, model

    def complete(self, prompt: str) -> str:
        """Send the prompt to Gemini and return the reply text, or raise ProviderError."""
        data = _post_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            headers={"x-goog-api-key": self.api_key},
            body={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
            },
        )
        try:
            text: str = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("the reply had no text") from exc
        return text


class GroqProvider:
    """Groq's OpenAI-compatible chat API, in JSON mode."""

    name: str = CopySource.GROQ

    def __init__(self, api_key: str, model: str) -> None:
        """Keep the key and the model name."""
        self.api_key, self.model = api_key, model

    def complete(self, prompt: str) -> str:
        """Send the prompt to Groq and return the reply text, or raise ProviderError."""
        data = _post_json(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            body={
                "model": self.model,
                "temperature": 0.4,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        try:
            text: str = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("the reply had no text") from exc
        return text


class FakeProvider:
    """Stand-in for AI_FAKE=true.

    Writes only the product name and features from the prompt's facts, so the text is always grounded and the flow
    can be shown or tested without keys. No network.
    """

    name: str = CopySource.FAKE

    def complete(self, prompt: str) -> str:
        """Return a grounded JSON reply built from the prompt's facts, without any network call."""
        try:
            facts = json.loads(prompt.split("FACTS:\n", 1)[1])
        except (IndexError, ValueError) as exc:
            raise ProviderError("the prompt had no facts") from exc
        name = str(facts.get("product_name") or "Our product")
        features = [str(f) for f in facts.get("key_features") or []][:2]
        description = " ".join([f"{name}."] + [f"{f}." for f in features])
        return json.dumps(
            {
                "description": description[:600],
                "headline": name[:60],
                "tagline": (features[0] if features else name)[:90],
                "cta": "Shop now",
            },
            ensure_ascii=False,
        )


def providers_from_settings(settings: Settings | AiSettings) -> list[Provider]:
    """Providers that have a key, in the order they are tried. AI_FAKE replaces them all, so a test never calls out.

    Args:
        settings: The app's settings, or only their `ai` group.
    """
    ai = settings.ai if isinstance(settings, Settings) else settings
    if getattr(ai, "fake", False):  # an object with only the key and model fields counts as not fake
        return [FakeProvider()]
    found: list[Provider] = []
    if ai.gemini_api_key:
        found.append(GeminiProvider(ai.gemini_api_key, ai.gemini_model))
    if ai.groq_api_key:
        found.append(GroqProvider(ai.groq_api_key, ai.groq_model))
    return found
