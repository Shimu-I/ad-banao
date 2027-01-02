"""The library of ready backgrounds (library_backgrounds). It belongs to the site, not to a workspace."""

from datetime import datetime
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import File, LibraryBackground
from app.domain.ai_background import STORED_PREFIX
from app.domain.backdrops import LOOK_VERSION, ColourFamily, LibraryPicture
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

    def to_look_at_again(self) -> list[tuple[int, str]]:
        """File id and storage key of the pictures that were asked about less than is asked now, the oldest first."""
        rows = (
            select(LibraryBackground.file_id, File.storage_key)
            .join(File, File.id == LibraryBackground.file_id)
            .where(_IN_USE, LibraryBackground.look_version < LOOK_VERSION)
            .order_by(LibraryBackground.file_id)
        )
        return [(file_id, key) for file_id, key in self.session.execute(rows)]

    def looked_at(self, file_id: int, *, taken_out: datetime | None) -> None:
        """Keep that a picture was looked at again; with a time it is taken out, and ads that show it keep it."""
        if taken_out:
            self.session.execute(update(File).where(File.id == file_id).values(deleted_at=taken_out))
        rows = update(LibraryBackground).where(LibraryBackground.file_id == file_id)
        self.session.execute(rows.values(look_version=LOOK_VERSION))

    def pictures(self) -> list[LibraryPicture]:
        """Those that an AI was asked everything about, as the matching wants them, by the key that a scene stores."""
        rows = (
            select(LibraryBackground, File.storage_key)
            .join(File, File.id == LibraryBackground.file_id)
            .where(_IN_USE, LibraryBackground.look_version == LOOK_VERSION)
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
