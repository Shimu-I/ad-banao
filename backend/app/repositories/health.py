"""The cheapest question the database can answer."""

from sqlalchemy import text
from sqlalchemy.orm import Session


class HealthRepository:
    """Asks the database whether it is there; reads no table."""

    def __init__(self, session: Session) -> None:
        """Use the session of the current unit of work."""
        self.session = session

    def ping(self) -> None:
        """Run `SELECT 1`; raises SQLAlchemyError when the database does not answer."""
        self.session.execute(text("SELECT 1"))
