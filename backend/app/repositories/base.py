"""The generic repositories the concrete ones build on: get, add and delete for one model.

TenantRepository is the kind for business data, where every read names its workspace.
"""

from typing import Generic, TypeVar

from sqlalchemy.orm import Session

from app.db.models import Ad, Audience, Brand, Brief, DesignSpecRecord, Product
from app.db.session import Base

T = TypeVar("T", bound=Base)
OwnedT = TypeVar("OwnedT", Brand, Product, Ad, Audience, Brief, DesignSpecRecord)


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


class TenantRepository(Generic[OwnedT]):
    """Rows that belong to a workspace. There is no way to read one without saying which workspace (ADR 0010).

    Args:
        session: The session of the unit of work this repository belongs to.
    """

    def __init__(self, session: Session) -> None:
        """Bind the repository to a session."""
        self.session = session

    def add(self, workspace_id: int, row: OwnedT) -> OwnedT:
        """Stage a new row in this workspace; the database refuses a parent from another one."""
        row.workspace_id = workspace_id
        self.session.add(row)
        return row
