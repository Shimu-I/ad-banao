"""Adapters for the free AI services that write text: one request each, no retries.

The prompt, parsing, fact checking and fallback live in app.domain.generation, which knows nothing about Gemini, Groq
or HTTP, so it can be tested with fake providers. Budgets, health and repair live in app.ai.router.
"""

import base64
import json
from collections.abc import Callable
from http import HTTPStatus
from typing import Any

import httpx

from app.core.config import AiSettings, Settings, chain_names
from app.domain.catalog import CopySource
from app.domain.generation import Provider, ProviderError, QuotaReachedError


def _post_json(url: str, *, headers: dict[str, str], body: dict[str, Any], timeout: float = 30.0) -> dict[str, Any]:
    try:
        response = httpx.post(url, headers=headers, json=body, timeout=timeout)
    except httpx.HTTPError as exc:
        raise ProviderError(f"network problem ({type(exc).__name__})") from exc
    if response.status_code == HTTPStatus.TOO_MANY_REQUESTS:
        raise QuotaReachedError("rate limit reached")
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


def _chat_body(model: str, prompt: str) -> dict[str, Any]:
    """The request of an OpenAI-compatible chat API, in JSON mode."""
    return {
        "model": model,
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": prompt}],
    }


def _chat_text(data: dict[str, Any]) -> str:
    try:
        text = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ProviderError("the reply had no text") from exc
    if not isinstance(text, str):
        raise ProviderError("the reply had no text")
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
            body=_chat_body(self.model, prompt),
        )
        return _chat_text(data)


class OpenRouterProvider:
    """OpenRouter's OpenAI-compatible chat API, in JSON mode; the settings accept only its free models."""

    name: str = CopySource.OPENROUTER

    def __init__(self, api_key: str, model: str) -> None:
        """Keep the key and the model name."""
        self.api_key, self.model = api_key, model

    def complete(self, prompt: str) -> str:
        """Send the prompt to OpenRouter and return the reply text, or raise ProviderError."""
        data = _post_json(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            body=_chat_body(self.model, prompt),
        )
        return _chat_text(data)


class CloudflareProvider:
    """A model on Cloudflare Workers AI, for text or for a question about a picture.

    Before the Llama vision model answers, the account's owner must accept Meta's licence once
    (docs/05-ai-engine.md). The app never does that for them; until then Cloudflare refuses the request.
    """

    name: str = CopySource.CLOUDFLARE

    def __init__(self, account_id: str, api_token: str, model: str) -> None:
        """Keep the account, its token and the model name."""
        self.account_id, self.api_token, self.model = account_id, api_token, model

    def complete(self, prompt: str) -> str:
        """Send the prompt in JSON mode and return the reply text, or raise ProviderError."""
        return self._run(prompt, {"temperature": 0.4, "response_format": {"type": "json_object"}})

    def complete_with_image(self, prompt: str, image: bytes) -> str:
        """Ask about one JPEG and return the reply text, or raise ProviderError. The vision model has no JSON mode."""
        picture = f"data:image/jpeg;base64,{base64.b64encode(image).decode()}"
        return self._run(prompt, {"temperature": 0, "image": picture})

    def _run(self, prompt: str, options: dict[str, Any]) -> str:
        data = _post_json(
            f"https://api.cloudflare.com/client/v4/accounts/{self.account_id}/ai/run/{self.model}",
            headers={"Authorization": f"Bearer {self.api_token}"},
            # Without max_tokens Workers AI stops after 256, which cuts Bangla ad text short. A plan needs about 3000.
            body={"messages": [{"role": "user", "content": prompt}], "max_tokens": 4096, **options},
        )
        try:
            reply = data["result"]["response"]
        except (KeyError, TypeError) as exc:
            raise ProviderError("the reply had no text") from exc
        if isinstance(reply, dict):  # JSON mode returns the object itself
            return json.dumps(reply, ensure_ascii=False)
        if not isinstance(reply, str):
            raise ProviderError("the reply had no text")
        return reply


class FakeProvider:
    """Stand-in for AI_FAKE=true.

    Writes only the product name and features from the prompt's facts, so the text is always grounded and the flow
    can be shown or tested without keys. For a plan it takes the first choices. No network.
    """

    name: str = CopySource.FAKE

    def complete(self, prompt: str) -> str:
        """Return a grounded JSON reply built from the prompt's facts, without any network call."""
        if "\nCHOICES:\n" in prompt:
            return self._plan(prompt)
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

    @staticmethod
    def _plan(prompt: str) -> str:
        """Three variants from the first choices of app.ai.planner.prompt."""
        choices, brief = prompt.split("\nCHOICES:\n", 1)[1].split("\n\nBRIEF:\n", 1)
        options, facts = json.loads(choices), json.loads(brief)["facts"]
        short = " ".join(str(facts["product_name"]).split()[:3])[:40]
        palettes, pairs = list(options["palette"]), list(options["type_pair"])
        variants = [
            {
                "archetype_id": archetype,
                "palette": palettes[number % len(palettes)],
                "type_pair": pairs[number % len(pairs)],
                "cta": options["cta"][number % len(options["cta"])],
                "copy_en": {"headline": short, "tagline": "", "description": f"{short}."},
                "copy_bn": {"headline": f"দেখুন {short}", "tagline": "", "description": f"দেখুন {short}।"},
                "background": {"source": "library", "tags": ["plain"], "prompt": "Calm empty backdrop"},
                "why": {},
            }
            for number, archetype in enumerate(list(options["archetype_id"])[:3])
        ]
        return json.dumps({"variants": variants}, ensure_ascii=False)


def _gemini(ai: AiSettings) -> Provider | None:
    return GeminiProvider(ai.gemini_api_key, ai.gemini_model) if ai.gemini_api_key else None


def _groq(ai: AiSettings) -> Provider | None:
    return GroqProvider(ai.groq_api_key, ai.groq_model) if ai.groq_api_key else None


def _openrouter(ai: AiSettings) -> Provider | None:
    return OpenRouterProvider(ai.openrouter_api_key, ai.openrouter_model) if ai.openrouter_api_key else None


def _cloudflare(ai: AiSettings) -> Provider | None:
    if not (ai.cloudflare_account_id and ai.cloudflare_api_token):
        return None
    return CloudflareProvider(ai.cloudflare_account_id, ai.cloudflare_api_token, ai.cloudflare_text_model)


_WRITERS: dict[str, Callable[[AiSettings], Provider | None]] = {
    CopySource.GEMINI: _gemini,
    CopySource.GROQ: _groq,
    CopySource.OPENROUTER: _openrouter,
    CopySource.CLOUDFLARE: _cloudflare,
}


def providers_from_settings(settings: Settings | AiSettings) -> list[Provider]:
    """Text providers that have a key, in the order they are tried; AI_FAKE replaces them all with a stand-in.

    Args:
        settings: The app's settings, or only their `ai` group.
    """
    ai = settings.ai if isinstance(settings, Settings) else settings
    if getattr(ai, "fake", False):  # an object with only the Gemini and Groq fields counts as not fake
        return [FakeProvider()]
    chain = chain_names(getattr(ai, "copy_chain", "gemini,groq"))
    return [provider for name in chain if (provider := _WRITERS[name](ai)) is not None]
