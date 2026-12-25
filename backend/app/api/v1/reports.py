"""Report a problem from the ad maker. Admins get it under the bell and on the Reports page."""

from fastapi import APIRouter

from app.api.v1.deps import Reports, SignedIn
from app.db.models import User
from app.schemas.reports import ReportCreate, ReportThanks

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("", operation_id="create_report", response_model=ReportThanks, status_code=201)
def report_issue(body: ReportCreate, reports: Reports, user: User = SignedIn) -> ReportThanks:
    """Save the report, log it, and tell every admin."""
    return reports.send(user.id, body)
