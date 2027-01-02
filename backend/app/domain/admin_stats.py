"""Date ranges and numbers for the admin dashboard. Pure functions; days are UTC days."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from app.domain.sentences import SaidError, say

PRESETS = ("today", "7d", "30d", "custom")
MAX_RANGE_DAYS = 366


class RangeError(SaidError, ValueError):
    """The chosen date range is not valid (end before start, or too long)."""

    pass


@dataclass(frozen=True)
class Span:
    """A stretch of time: from start up to, but not including, end."""

    start: datetime
    end: datetime


@dataclass(frozen=True)
class Work:
    """What one account did in a period: how often it signed in, and how many actions it took."""

    sign_ins: int = 0
    actions: int = 0

    @property
    def total(self) -> int:
        """Sign-ins and actions together, the order of the Top users list."""
        return self.sign_ins + self.actions

    def plus(self, *, sign_ins: int, actions: int) -> "Work":
        """This work with more added."""
        return Work(self.sign_ins + sign_ins, self.actions + actions)


def as_utc(moment: datetime) -> datetime:
    """The same instant in UTC; a moment without a zone (as SQLite returns them) already is UTC."""
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)


def whole_days(start: date, end: date) -> Span:
    """The span that covers both days and every day between them."""
    return Span(
        datetime.combine(start, time.min, tzinfo=UTC),
        datetime.combine(end + timedelta(days=1), time.min, tzinfo=UTC),
    )


def resolve_range(preset: str, today: date, start: date | None = None, end: date | None = None) -> tuple[date, date]:
    """Inclusive (first_day, last_day) for a preset. 7d means today and the 6 days before."""
    if preset == "today":
        return today, today
    if preset == "7d":
        return today - timedelta(days=6), today
    if preset == "30d":
        return today - timedelta(days=29), today
    if preset == "custom":
        if start is None or end is None:
            raise RangeError(say("admin.pick_dates"))
        if start > end:
            raise RangeError(say("admin.dates_mixed_up"))
        if (end - start).days + 1 > MAX_RANGE_DAYS:
            raise RangeError(say("admin.too_many_days", most=MAX_RANGE_DAYS))
        return start, end
    raise RangeError(say("admin.unknown_period"))


def previous_range(start: date, end: date) -> tuple[date, date]:
    """The period of the same length that ends the day before `start`."""
    days = (end - start).days + 1
    return start - timedelta(days=days), start - timedelta(days=1)


def pct_change(current: int, previous: int) -> float | None:
    """Percent change, rounded to a whole number. None when there is nothing to compare to."""
    if previous <= 0:
        return None
    return round((current - previous) * 100 / previous)


def day_list(start: date, end: date) -> list[date]:
    """Return every day from start to end, both included."""
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def fill_days(start: date, end: date, counts: dict[date, int]) -> list[dict[str, Any]]:
    """One point per day in the range, zero where nothing happened."""
    return [{"date": d.isoformat(), "count": int(counts.get(d, 0))} for d in day_list(start, end)]
