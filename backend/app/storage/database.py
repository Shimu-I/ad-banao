"""Storage inside the application database, for hosts whose disk is erased on each deploy."""

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.storage.errors import StorageUnavailableError
from app.storage.keys import check_key


class DatabaseStorage:
    """Keeps files in the application database (table ``stored_files``). No extra account is needed.

    Fine for a demo with a few dozen photos (the free Neon database holds 1 GB for everything).
    Switch to a bucket (STORAGE_BACKEND=s3) when there are many photos.
    """

    def __init__(self, session_factory: Callable[[], Session]) -> None:
        """Use the given session factory for every call."""
        self._session = session_factory

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        """Store or replace the bytes under the key."""
        from app.db.models import StoredFile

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
        from app.db.models import StoredFile

        with self._session() as db:
            row = db.get(StoredFile, check_key(key))
            return bytes(row.data) if row else None

    def exists(self, key: str) -> bool:
        """True when the key is stored."""
        from app.db.models import StoredFile

        with self._session() as db:
            return db.get(StoredFile, check_key(key)) is not None

    def delete(self, key: str) -> None:
        """Remove the key, if present."""
        from app.db.models import StoredFile

        with self._session() as db:
            row = db.get(StoredFile, check_key(key))
            if row is not None:
                db.delete(row)
                db.commit()

    def check(self) -> None:
        """Raise StorageUnavailableError unless the table of files can be read."""
        from app.db.models import StoredFile

        try:
            with self._session() as db:
                db.execute(select(StoredFile.key).limit(1))
        except SQLAlchemyError as exc:
            raise StorageUnavailableError("the table of files cannot be read") from exc
