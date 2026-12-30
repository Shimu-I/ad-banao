"""Storage inside the application database, for hosts whose disk is erased on each deploy."""

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models import StoredFile
from app.storage.errors import StorageUnavailableError
from app.storage.keys import check_key
from app.storage.objects import StoredObject


class DatabaseStorage:
    """Keeps files in the application database (table ``stored_files``). No extra account is needed.

    Fine for a demo with a few dozen photos: they share the free database's space with everything else.
    `python -m app.cli copy-files` copies them to a bucket (STORAGE_BACKEND=s3).
    """

    def __init__(self, session_factory: Callable[[], Session]) -> None:
        """Use the given session factory for every call."""
        self._session = session_factory

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        """Store or replace the bytes under the key."""
        check_key(key)
        with self._session() as db:
            row = db.get(StoredFile, key)
            if row is None:
                db.add(StoredFile(key=key, content_type=content_type, data=data, size_bytes=len(data)))
            else:
                row.content_type, row.data, row.size_bytes = content_type, data, len(data)
                row.created_at = datetime.now(UTC)
            db.commit()

    def get(self, key: str) -> bytes | None:
        """Return the bytes for the key, or None."""
        with self._session() as db:
            row = db.get(StoredFile, check_key(key))
            return bytes(row.data) if row else None

    def exists(self, key: str) -> bool:
        """True when the key is stored."""
        with self._session() as db:
            return db.get(StoredFile, check_key(key)) is not None

    def delete(self, key: str) -> None:
        """Remove the key, if present."""
        with self._session() as db:
            row = db.get(StoredFile, check_key(key))
            if row is not None:
                db.delete(row)
                db.commit()

    def objects(self, folder: str) -> list[StoredObject]:
        """Every row of the folder, without its bytes; a list, so no transaction stays open while it is used."""
        columns = select(StoredFile.key, StoredFile.created_at, StoredFile.size_bytes)
        with self._session() as db:
            rows = db.execute(columns.where(StoredFile.key.startswith(f"{folder}/", autoescape=True))).all()
        return [StoredObject(key, _utc(stored_at), size) for key, stored_at, size in rows]

    def stored_at(self, key: str) -> datetime | None:
        """When the row was last written, or None."""
        with self._session() as db:
            found = db.scalar(select(StoredFile.created_at).where(StoredFile.key == check_key(key)))
        return None if found is None else _utc(found)

    def delete_older(self, key: str, before: datetime) -> bool:
        """Remove the row if it was written before the moment; one statement, so an upload cannot come in between."""
        old = delete(StoredFile).where(StoredFile.key == check_key(key), StoredFile.created_at < before)
        with self._session() as db:
            removed = db.scalar(old.returning(StoredFile.key)) is not None
            db.commit()
        return removed

    def listing(self) -> list[tuple[str, str]]:
        """The key and content type of everything stored, in the order of the keys and without the bytes."""
        with self._session() as db:
            rows = db.execute(select(StoredFile.key, StoredFile.content_type).order_by(StoredFile.key)).all()
        return [(key, content_type) for key, content_type in rows]

    def link(self, key: str) -> None:
        """No address of its own: the app serves the bytes."""

    def check(self) -> None:
        """Raise StorageUnavailableError unless the table of files can be read."""
        try:
            with self._session() as db:
                db.execute(select(StoredFile.key).limit(1))
        except SQLAlchemyError as exc:
            raise StorageUnavailableError("the table of files cannot be read") from exc


def _utc(moment: datetime) -> datetime:
    """SQLite gives back times without their zone; they are written in UTC."""
    return moment.astimezone(UTC) if moment.tzinfo else moment.replace(tzinfo=UTC)
