"""The library of ready backgrounds (library_backgrounds). It belongs to the site, not to a workspace."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import File, LibraryBackground
from app.domain.ai_background import STORED_PREFIX
from app.domain.backdrops import ColourFamily, LibraryPicture
from app.repositories.base import Repository

_IN_USE = File.deleted_at.is_(None)


class LibraryRepository(Repository[LibraryBackground]):
    """Adds pictures and hands them out. One whose file is marked as deleted was taken out by a person."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, LibraryBackground)

    def store(self, file: dict[str, Any], picture: LibraryBackground) -> None:
        """Add a picture with the row of its file, which belongs to nobody."""
        row = File(**file)
        self.session.add(row)
        self.session.flush()
        picture.file_id = row.id
        self.add(picture)

    def in_use(self) -> list[LibraryBackground]:
        """The rows of the pictures that ads may get, the oldest first."""
        rows = select(LibraryBackground).join(File, File.id == LibraryBackground.file_id).where(_IN_USE)
        return list(self.session.scalars(rows.order_by(LibraryBackground.file_id)))

    def pictures(self) -> list[LibraryPicture]:
        """The same pictures as the matching wants them, under the key that a scene stores."""
        rows = (
            select(LibraryBackground, File.storage_key)
            .join(File, File.id == LibraryBackground.file_id)
            .where(_IN_USE)
            .order_by(LibraryBackground.file_id)
        )
        return [
            LibraryPicture(
                key=STORED_PREFIX + key,
                dark=one.dark,
                families=frozenset(ColourFamily(family) for family in one.families),
                looks=(one.look,) if one.look else (),
                occasions=(one.occasion,) if one.occasion else (),
                tags=tuple(one.tags),
            )
            for one, key in self.session.execute(rows)
        ]
