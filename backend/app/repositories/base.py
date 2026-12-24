"""The generic repository every concrete repository builds on: get, add and delete for one model."""

from typing import Generic, TypeVar

from sqlalchemy.orm import Session

from app.db.session import Base

T = TypeVar("T", bound=Base)


class Repository(Generic[T]):
    """Reads and writes one table through the unit of work's session; it never commits.

    Args:
        session: The session of the unit of work this repository belongs to.
        model: The table model this repository handles.
    """

    def __init__(self, session: Session, model: type[T]) -> None:
        """Bind the repository to a session and a model."""
        self.session = session
        self.model = model

    def get(self, row_id: int) -> T | None:
        """The row with this primary key, or None."""
        return self.session.get(self.model, row_id)

    def add(self, row: T) -> T:
        """Stage a new row; it is written at the next flush or commit."""
        self.session.add(row)
        return row

    def delete(self, row: T) -> None:
        """Stage the row's removal."""
        self.session.delete(row)
