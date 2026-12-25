"""Follow long work that was queued with `Prefer: respond-async` (see the ads routes)."""

from fastapi import APIRouter

from app.api.v1.common import PathId
from app.api.v1.deps import Jobs, SignedIn
from app.db.models import User
from app.schemas.jobs import JobRead

router = APIRouter(tags=["jobs"])


@router.get("/jobs/{job_id}", operation_id="get_job", response_model=JobRead)
def read_job(job_id: PathId, jobs: Jobs, user: User = SignedIn) -> JobRead:
    """Where a job stands: queued, running, succeeded (with the ad it made) or failed (with the reason)."""
    return jobs.read(user.id, job_id)
