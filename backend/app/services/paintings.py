"""Paints one background and counts it for the whole site, whoever asked for it (P5-14, ADR 0053).

The count is in ai_provider_usage under a name of its own: the router's Cloudflare budget is for texts and looks.
"""

from collections.abc import Callable
from datetime import UTC, datetime

from app.core.config import Settings
from app.domain.quotas import quota_day
from app.providers import backgrounds as painter
from app.repositories import ProviderCallRepository
from app.services.uow import UnitOfWork

PAINTINGS = "cloudflare_paintings"


class PaintingsUsedUpError(Exception):
    """The site has painted as many backgrounds today as the caller allows."""


def paint(units: Callable[[], UnitOfWork], settings: Settings, prompt: str, limit: int | None = None) -> bytes:
    """Count one painting for today and make it. Call it with no transaction open.

    One that fails stays counted, because the service may have used its allowance for it.

    Args:
        units: Opens a unit of work for the count.
        settings: The painter's keys.
        prompt: What to paint.
        limit: The most paintings of the whole site today; None counts without a limit.

    Raises:
        PaintingsUsedUpError: The limit is reached; nothing was painted.
        AiBackgroundError: There is no picture.
    """
    with units() as uow:
        allowed = ProviderCallRepository(uow.session).take(PAINTINGS, quota_day(datetime.now(UTC)), limit)
        uow.commit()
    if not allowed:
        raise PaintingsUsedUpError
    return painter.generate(settings, prompt)
