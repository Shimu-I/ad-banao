"""What each person used of their daily allowances (ai_usage)."""

from datetime import date

from sqlalchemy import update
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app.db.models import AiUsage
from app.domain.quotas import QuotaKind
from app.repositories.base import Repository


class QuotaRepository(Repository[AiUsage]):
    """Counts units per person, day and kind."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, AiUsage)

    def consume(self, user_id: int, day: date, kind: QuotaKind, units: int, limit: int) -> bool:
        """Add the units if the total stays within the limit; False when it would not, and then nothing changes.

        One statement, so parallel tries cannot pass the limit together.
        """
        if units > limit:  # the condition below guards only a row that is already there
            return False
        dialect = postgresql if self.session.get_bind().dialect.name == "postgresql" else sqlite
        total = AiUsage.units + units
        statement = (
            dialect.insert(AiUsage)
            .values(user_id=user_id, day=day, kind=kind, units=units)
            .on_conflict_do_update(
                index_elements=[AiUsage.user_id, AiUsage.day, AiUsage.kind],
                set_={"units": total},
                where=total <= limit,
            )
            .returning(AiUsage.units)
        )
        return self.session.execute(statement).scalar_one_or_none() is not None

    def refund(self, user_id: int, day: date, kind: QuotaKind, units: int) -> None:
        """Take the units off again; units that were never counted change nothing."""
        self.session.execute(
            update(AiUsage)
            .where(AiUsage.user_id == user_id, AiUsage.day == day, AiUsage.kind == kind, AiUsage.units >= units)
            .values(units=AiUsage.units - units),
            execution_options={"synchronize_session": False},
        )
