"""The catalogue of stored pictures (files)."""

from collections.abc import Sequence
from typing import Any

from sqlalchemy import ColumnElement, delete, func, or_, select, update
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app.db.models import File, User


class FileRepository:
    """Finds and adds rows of files. Every method says whose files: a workspace's, or one person's profile photos."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        self.session = session

    def put(self, workspace_id: int | None, created_by: int, values: dict[str, Any]) -> File:
        """The row of this picture, made now unless the workspace (or the person) has it already.

        One statement decides, so two uploads of one picture at the same moment share a row. A row that was marked as
        deleted is in use again; that statement locks it, so the clean-up cannot take it before this is saved.
        """
        dialect = postgresql if self.session.get_bind().dialect.name == "postgresql" else sqlite
        new = dialect.insert(File).values(workspace_id=workspace_id, created_by=created_by, **values)
        in_use = {"deleted_at": None}
        if workspace_id is None:
            whose: ColumnElement[bool] = File.workspace_id.is_(None) & (File.created_by == created_by)
            personal = [File.created_by, File.storage_key]
            upsert = new.on_conflict_do_update(
                index_elements=personal, index_where=File.workspace_id.is_(None), set_=in_use
            )
        else:
            whose = File.workspace_id == workspace_id
            upsert = new.on_conflict_do_update(index_elements=[File.workspace_id, File.storage_key], set_=in_use)
        self.session.execute(upsert)
        found = select(File).where(whose, File.storage_key == values["storage_key"])
        return self.session.scalars(found.execution_options(populate_existing=True)).one()

    def keys_of(self, user_id: int, workspace_ids: Sequence[int]) -> list[str]:
        """The storage keys of everything in these workspaces, and of the person's profile photos."""
        return list(self.session.scalars(select(File.storage_key).where(_of(user_id, workspace_ids)).distinct()))

    def erase(self, user_id: int, workspace_ids: Sequence[int]) -> None:
        """Delete those rows. What the workspaces made of them must be gone already."""
        self.session.execute(update(User).where(User.id == user_id).values(avatar_file_id=None))
        self.session.execute(delete(File).where(_of(user_id, workspace_ids)))

    def lacks_facts(self, key: str) -> bool:
        """True when a row of this picture, in any workspace, has an empty hash, size or dimension."""
        return self.session.scalar(select(File.id).where(File.storage_key == key, _LACKS_FACTS).limit(1)) is not None

    def fill_facts(self, key: str, facts: dict[str, str | int]) -> int:
        """Fill the empty ones of these columns in every row of the picture, in any workspace; what is known stays.

        Returns:
            How many rows had something to fill.
        """
        empty = or_(*(File.__table__.c[name].is_(None) for name in facts))
        values = {name: func.coalesce(File.__table__.c[name], value) for name, value in facts.items()}
        rows = update(File).where(File.storage_key == key, empty).values(values).returning(File.id)
        return len(self.session.scalars(rows.execution_options(synchronize_session=False)).all())


_LACKS_FACTS = or_(File.sha256.is_(None), File.byte_size.is_(None), File.width.is_(None), File.height.is_(None))


def _of(user_id: int, workspace_ids: Sequence[int]) -> ColumnElement[bool]:
    return or_(File.workspace_id.in_(workspace_ids), File.workspace_id.is_(None) & (File.created_by == user_id))
