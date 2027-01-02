"""Daily allowances as pure rules: what is counted, and when a day begins and ends. No I/O.

A day is a UTC day, as in the AI router: the free allowances of the providers are new then too.
"""

import math
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum


class QuotaKind(StrEnum):
    """What one person may use only so often a day."""

    AI_BACKGROUND = "ai_background"
    AD_VARIANTS = "ad_variants"


def quota_day(now: datetime) -> date:
    """The day that use at this moment counts for."""
    return now.astimezone(UTC).date()


def seconds_to_next_day(now: datetime) -> int:
    """Whole seconds until every allowance is new, at least one."""
    midnight = datetime.combine(quota_day(now) + timedelta(days=1), datetime.min.time(), UTC)
    return max(1, math.ceil((midnight - now).total_seconds()))
