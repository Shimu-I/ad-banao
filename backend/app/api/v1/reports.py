"""Report a problem from the ad maker. Admins get it under the bell and on the Reports page."""

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.deps import get_current_user
from app.core.errors import QuotaExceededError, ValidationFailedError
from app.db import activity
from app.db.models import IssueReport, User
from app.db.session import get_db
from app.domain import events
from app.schemas.reports import ReportCreate, ReportThanks
from app.services import notifications as notes

router = APIRouter(prefix="/reports", tags=["reports"])

MIN_LENGTH = 5
PER_DAY = 10  # reports one person can send in a day, so the page cannot be flooded


@router.post("", operation_id="create_report", response_model=ReportThanks, status_code=201)
def report_issue(
    body: ReportCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> ReportThanks:
    """Save the report, log it, and tell every admin."""
    since = datetime.now(UTC) - timedelta(days=1)
    today = db.scalar(
        select(func.count())
        .select_from(IssueReport)
        .where(IssueReport.user_id == user.id, IssueReport.created_at >= since)
    )
    if (today or 0) >= PER_DAY:
        raise QuotaExceededError("You have sent many reports today. We will look at them. Try again tomorrow.")
    message = body.message.strip()
    if len(message) < MIN_LENGTH:
        raise ValidationFailedError("Tell us a little more about the problem.")
    report = IssueReport(user_id=user.id, message=message, page=body.page.strip() or "create")
    db.add(report)
    db.flush()
    activity.record(db, events.ISSUE_REPORTED, user.id, detail=message[:200])
    notes.notify_admins(db, "New problem report", f"{user.display_name}: {message[:300]}", notes.KIND_REPORT)
    db.commit()
    return ReportThanks(id=report.id)
