"""Problem reports with the person who wrote them."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import IssueReport, User
from app.repositories.base import Repository


class ReportRepository(Repository[IssueReport]):
    """Reports people sent from the ad maker."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, IssueReport)

    def newest(self, status: str | None, *, before: int | None, limit: int) -> list[tuple[IssueReport, User | None]]:
        """The newest reports with their writer (None once the account is gone), of one status when given."""
        stmt = select(IssueReport, User).join(User, User.id == IssueReport.user_id, isouter=True)
        if status is not None:
            stmt = stmt.where(IssueReport.status == status)
        if before is not None:
            stmt = stmt.where(IssueReport.id < before)
        rows = self.session.execute(stmt.order_by(IssueReport.id.desc()).limit(limit))
        return [(report, writer) for report, writer in rows]

    def count_open(self) -> int:
        """How many reports still wait for an answer."""
        stmt = select(func.count()).select_from(IssueReport).where(IssueReport.status == "open")
        return self.session.scalar(stmt) or 0
