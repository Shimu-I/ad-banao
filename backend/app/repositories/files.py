"""The catalogue of stored pictures (files)."""

from collections.abc import Sequence
from typing import Any

from sqlalchemy import ColumnElement, delete, or_, select, update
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
        deleted is in use again.
        """
        dialect = postgresql if self.session.get_bind().dialect.name == "postgresql" else sqlite
        new = dialect.insert(File).values(workspace_id=workspace_id, created_by=created_by, **values)
        self.session.execute(new.on_conflict_do_nothing())
        whose = File.workspace_id == workspace_id
        if workspace_id is None:
            whose = File.workspace_id.is_(None) & (File.created_by == created_by)
        file = self.session.scalars(select(File).where(whose, File.storage_key == values["storage_key"])).one()
        file.deleted_at = None
        return file

    def keys_of(self, user_id: int, workspace_ids: Sequence[int]) -> list[str]:
        """The storage keys of everything in these workspaces, and of the person's profile photos."""
        return list(self.session.scalars(select(File.storage_key).where(_of(user_id, workspace_ids)).distinct()))

    def erase(self, user_id: int, workspace_ids: Sequence[int]) -> None:
        """Delete those rows. What the workspaces made of them must be gone already."""
        self.session.execute(update(User).where(User.id == user_id).values(avatar_file_id=None))
        self.session.execute(delete(File).where(_of(user_id, workspace_ids)))


def _of(user_id: int, workspace_ids: Sequence[int]) -> ColumnElement[bool]:
    return or_(File.workspace_id.in_(workspace_ids), File.workspace_id.is_(None) & (File.created_by == user_id))
