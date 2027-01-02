"""The catalogue of rules (check_rules). It belongs to the site, not to a workspace."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import CheckRule
from app.domain.check_rules import RuleDefinition
from app.repositories.base import Repository


class CheckRuleRepository(Repository[CheckRule]):
    """Reads the rules; the migrations write them."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, CheckRule)

    def definitions(self) -> tuple[RuleDefinition, ...]:
        """Every rule of the catalogue."""
        return tuple(
            RuleDefinition(
                row.code, row.module.value, row.tier, row.default_severity.value, row.blocking, row.description
            )
            for row in self.session.scalars(select(CheckRule).order_by(CheckRule.code))
        )
