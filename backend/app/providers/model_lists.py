"""Asks each AI service which models it offers and logs a warning for a configured one that is not there (REG-001).

Services retire models. The app then keeps running on basic text, and without this line nobody would know why.
"""

import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Any

import httpx

from app.ai.router import VisionProvider
from app.core.config import AiSettings, Settings
from app.domain.catalog import CopySource
from app.domain.generation import Provider
from app.providers import backgrounds
from app.providers.llm import providers_from_settings
from app.providers.vision import photo_checkers

log = logging.getLogger(__name__)

_TIMEOUT = 10.0


def _get(url: str, headers: dict[str, str], params: dict[str, str | int] | None = None) -> dict[str, Any]:
    response = httpx.get(url, headers=headers, params=params, timeout=_TIMEOUT)
    response.raise_for_status()
    data: dict[str, Any] = response.json()
    return data


def _gemini(ai: AiSettings, _wanted: set[str]) -> set[str]:
    data = _get(
        "https://generativelanguage.googleapis.com/v1beta/models",
        {"x-goog-api-key": ai.gemini_api_key},
        {"pageSize": 1000},
    )
    return {model["name"].removeprefix("models/") for model in data["models"]}


def _groq(ai: AiSettings, _wanted: set[str]) -> set[str]:
    data = _get("https://api.groq.com/openai/v1/models", {"Authorization": f"Bearer {ai.groq_api_key}"})
    return {model["id"] for model in data["data"]}


def _openrouter(ai: AiSettings, _wanted: set[str]) -> set[str]:
    data = _get(
        "https://openrouter.ai/api/v1/models", {"Authorization": f"Bearer {ai.openrouter_api_key}"}, {"limit": 1000}
    )
    return {model["id"] for model in data["data"]}


def _cloudflare(ai: AiSettings, wanted: set[str]) -> set[str]:
    """Search for each model by name, because Cloudflare gives its list in pages."""
    headers = {"Authorization": f"Bearer {ai.cloudflare_api_token}"}
    found = [
        _get(
            f"https://api.cloudflare.com/client/v4/accounts/{ai.cloudflare_account_id}/ai/models/search",
            headers,
            {"search": name.rsplit("/", 1)[-1]},
        )["result"]
        for name in sorted(wanted)
    ]
    return {model["name"] for models in found for model in models}


_LISTS: dict[str, Callable[[AiSettings, set[str]], set[str]]] = {
    CopySource.GEMINI: _gemini,
    CopySource.GROQ: _groq,
    CopySource.OPENROUTER: _openrouter,
    CopySource.CLOUDFLARE: _cloudflare,
}


def models_in_use(settings: Settings) -> dict[str, set[str]]:
    """The models the app may call, by service; a service without a key, or in no chain, is left out."""
    models: dict[str, set[str]] = defaultdict(set)
    if settings.ai.fake:
        return models
    providers: list[Provider | VisionProvider] = [*providers_from_settings(settings), *photo_checkers(settings)]
    for provider in providers:
        models[provider.name].add(getattr(provider, "model", ""))
    if backgrounds.available(settings):
        models[CopySource.CLOUDFLARE].add(settings.ai.cloudflare_image_model)
    return models


def log_missing_models(settings: Settings) -> None:
    """Log for each service in use whether it still offers the configured models. Never raises for a failed call."""
    for service, wanted in models_in_use(settings).items():
        try:
            offered = _LISTS[service](settings.ai, wanted)
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError, AttributeError) as exc:
            log.warning("AI models: the list of %s could not be read (%s)", service, _reason(exc))
            continue
        for name in sorted(wanted - offered):
            log.warning("AI models: %s does not offer %s; choose another in the settings", service, name)
        if wanted <= offered:
            log.info("AI models: %s offers %s", service, ", ".join(sorted(wanted)))


def _reason(exc: Exception) -> str:
    """What went wrong, without the address, which holds the account's id for some services."""
    if isinstance(exc, httpx.HTTPStatusError):
        return f"status {exc.response.status_code}"
    return type(exc).__name__
