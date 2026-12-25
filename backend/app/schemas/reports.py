"""Shapes for issue reports."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.pagination import CursorPage, CursorQuery
from app.schemas.types import UtcDateTime


class ReportCreate(BaseModel):
    """What a person writes when something goes wrong."""

    message: str = Field(min_length=5, max_length=2000)
    page: str = Field(default="create", max_length=40)


class ReportThanks(BaseModel):
    """The answer to a new report."""

    id: int


class ReportResolve(BaseModel):
    """An admin closes a report, with an optional answer the person sees under their bell."""

    reply: str = Field(default="", max_length=1000)


class AdminReport(BaseModel):
    """One report as the admin Reports page lists it."""

    id: int
    user_id: int | None
    email: str | None
    display_name: str | None
    message: str
    page: str
    status: str
    reply: str | None
    created_at: UtcDateTime
    resolved_at: UtcDateTime | None


class ReportListQuery(CursorQuery):
    """Which reports to list, the open ones unless asked otherwise."""

    status: Literal["open", "resolved", "all"] = "open"
    limit: int = Field(default=100, ge=1, le=200)


class AdminReportList(CursorPage[AdminReport]):
    """One page of reports, newest first, with how many are open in all."""

    open: int
