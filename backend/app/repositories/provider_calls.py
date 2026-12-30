"""How many calls each AI provider got per day (ai_provider_usage)."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app.db.models import AiProviderUsage
from app.repositories.base import Repository


class ProviderCallRepository(Repository[AiProviderUsage]):
    """Counts calls per provider and day, for the whole site."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, AiProviderUsage)

    def take(self, provider: str, day: date, limit: int | None) -> bool:
        """Count one call if the total stays within the limit; False when it would not, and then nothing changes.

        One statement, so parallel calls cannot pass the limit together. None means no limit.
        """
        if limit is not None and limit < 1:  # the condition below guards only a row that is already there
            return False
        dialect = postgresql if self.session.get_bind().dialect.name == "postgresql" else sqlite
        statement = (
            dialect.insert(AiProviderUsage)
            .values(day=day, provider=provider, calls=1)
            .on_conflict_do_update(
                index_elements=[AiProviderUsage.day, AiProviderUsage.provider],
                set_={"calls": AiProviderUsage.calls + 1},
                where=None if limit is None else AiProviderUsage.calls < limit,
            )
            .returning(AiProviderUsage.calls)
        )
        return self.session.execute(statement).scalar_one_or_none() is not None

    def used(self, provider: str, day: date) -> int:
        """How many calls were counted for the provider on the day."""
        statement = select(AiProviderUsage.calls).where(
            AiProviderUsage.day == day, AiProviderUsage.provider == provider
        )
        return self.session.scalar(statement) or 0
