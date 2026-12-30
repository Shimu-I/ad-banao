"""Query parameters of the admin routes, one model per kind of list."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.types import DbId


class PeriodQuery(BaseModel):
    """The days the numbers cover; start and end are read only for "custom"."""

    period: Literal["today", "7d", "30d", "custom"] = "7d"
    start: date | None = None
    end: date | None = None


class AnalyticsQuery(PeriodQuery):
    """The days the analytics cover, a month unless asked otherwise."""

    period: Literal["today", "7d", "30d", "custom"] = "30d"


class UserQuery(BaseModel):
    """Which users to list."""

    q: str | None = Field(default=None, max_length=100)
    status: Literal["all", "active", "suspended"] = "all"
    role: Literal["all", "user", "admin"] = "all"
    language: Literal["all", "en", "bn"] = "all"


class UserPageQuery(UserQuery):
    """One sorted page of the user list."""

    sort: str = "joined"
    direction: Literal["asc", "desc"] = "desc"
    page: int = Field(default=1, ge=1, le=100_000)
    per_page: int = Field(default=25, ge=1, le=100)


class ActivityExportQuery(BaseModel):
    """Which activity lines to download, the last month unless asked otherwise."""

    period: Literal["all", "today", "7d", "30d", "custom"] = "30d"
    start: date | None = None
    end: date | None = None
    group: Literal["all", "signin", "content", "account", "admin"] = "all"
    event_type: str | None = Field(default=None, max_length=40)
    user_id: DbId | None = None


class ActivityPageQuery(ActivityExportQuery):
    """One page of the activity log, from the beginning unless a period is given."""

    period: Literal["all", "today", "7d", "30d", "custom"] = "all"
    page: int = Field(default=1, ge=1, le=100_000)
    per_page: int = Field(default=25, ge=1, le=100)
