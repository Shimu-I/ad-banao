"""ReportService: a person tells the admins about a problem from the ad maker."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from app.core.errors import NotFoundError, QuotaExceededError, ValidationFailedError
from app.db.models import IssueReport
from app.domain import events
from app.domain.events import DomainEvent
from app.repositories import ReportRepository, UserRepository
from app.schemas.reports import ReportCreate, ReportThanks
from app.services import notifications as notes
from app.services.uow import UnitOfWork

MIN_LENGTH = 5
PER_DAY = 10  # reports one person can send in a day, so the page cannot be flooded


class ReportService:
    """The report use case for one request.

    Args:
        units: Opens a unit of work (one transaction, events published after commit).
    """

    def __init__(self, units: Callable[[], UnitOfWork]) -> None:
        """Keep the unit of work factory."""
        self._units = units

    def send(self, user_id: int, command: ReportCreate) -> ReportThanks:
        """Save the report and tell every admin.

        Raises:
            QuotaExceededError: The person already sent PER_DAY reports in the last 24 hours.
            ValidationFailedError: The message is too short to act on.
        """
        with self._units() as uow:
            reports = ReportRepository(uow.session)
            if reports.count_by_since(user_id, datetime.now(UTC) - timedelta(days=1)) >= PER_DAY:
                raise QuotaExceededError("You have sent many reports today. We will look at them. Try again tomorrow.")
            message = command.message.strip()
            if len(message) < MIN_LENGTH:
                raise ValidationFailedError("Tell us a little more about the problem.")
            writer = UserRepository(uow.session).get(user_id)
            if writer is None:
                raise NotFoundError("User not found")
            report = reports.add(IssueReport(user_id=user_id, message=message, page=command.page.strip() or "create"))
            body = f"{writer.display_name}: {message[:300]}"
            notes.notify_admins(uow.session, "New problem report", body, notes.KIND_REPORT)
            uow.record(DomainEvent(events.ISSUE_REPORTED, user_id, message[:200]))
            uow.commit()
            return ReportThanks(id=report.id)
