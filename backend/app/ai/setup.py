"""Builds the app's AI router from its settings."""

from app.ai.router import AiRouter, AiTask, CallCounts
from app.core.config import AiSettings, Settings
from app.domain.catalog import CopySource
from app.providers.llm import providers_from_settings
from app.providers.vision import photo_checkers


def daily_budgets(ai: AiSettings) -> dict[str, int]:
    """The most calls a day to each provider, by its name."""
    return {
        CopySource.GEMINI: ai.gemini_daily_budget,
        CopySource.GROQ: ai.groq_daily_budget,
        CopySource.OPENROUTER: ai.openrouter_daily_budget,
        CopySource.CLOUDFLARE: ai.cloudflare_daily_budget,
    }


def router_from_settings(settings: Settings | AiSettings, calls: CallCounts | None = None) -> AiRouter:
    """The router with every provider that has a key, in the order and with the daily budgets of the settings.

    Args:
        settings: Keys, chains and budgets.
        calls: Where calls are counted; without it, in memory.
    """
    ai = settings.ai if isinstance(settings, Settings) else settings
    writers = providers_from_settings(ai)
    return AiRouter(
        {AiTask.COPY: writers, AiTask.BRIEF: writers, AiTask.PLAN: writers, AiTask.VISION: photo_checkers(ai)},
        daily_budgets(ai),
        calls=calls,
    )
