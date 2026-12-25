"""Shapes for long work that runs as a job."""

from typing import Any

from pydantic import BaseModel, ConfigDict

from app.domain.jobs import JobKind, JobStatus
from app.schemas.types import UtcDateTime


class JobAccepted(BaseModel):
    """The work is queued; poll GET /jobs/{job_id}."""

    job_id: int
    status: JobStatus


class JobResult(BaseModel):
    """What a finished ad job made: the ad, and the exact content it had then."""

    ad_id: int
    content_hash: str | None


class JobError(BaseModel):
    """Why a job failed: the status and error the request itself would have answered with."""

    status: int
    code: str
    message: str
    details: dict[str, Any] | None


class JobRead(BaseModel):
    """A job as the person who asked for it sees it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: JobKind
    status: JobStatus
    attempts: int
    result: JobResult | None
    error: JobError | None
    created_at: UtcDateTime
    finished_at: UtcDateTime | None
