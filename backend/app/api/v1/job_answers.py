"""The 202 answer of routes that can do their work as a job."""

from typing import Any

from fastapi.responses import JSONResponse

from app.schemas.jobs import JobAccepted

JOB_ANSWER: dict[int | str, dict[str, Any]] = {
    202: {"model": JobAccepted, "description": "Asked with `Prefer: respond-async`: queued; poll GET /jobs/{job_id}."}
}


def accepted(job: JobAccepted) -> JSONResponse:
    """Say that the work is queued and where to follow it."""
    headers = {"Location": f"/api/v1/jobs/{job.job_id}", "Preference-Applied": "respond-async"}
    return JSONResponse(job.model_dump(mode="json"), status_code=202, headers=headers)
