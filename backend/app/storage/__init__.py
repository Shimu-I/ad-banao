"""Where uploaded files live: local disk (development), the app database (no extra account) or an S3 bucket.

The database stores only a *key* such as ``products/<sha256>.jpg``. The same key works with both backends,
so moving from disk to a bucket changes no database rows.
"""

from collections.abc import Callable, Iterable
from datetime import datetime
from typing import Protocol

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.storage.database import DatabaseStorage
from app.storage.errors import StorageUnavailableError as StorageUnavailableError
from app.storage.local import LocalStorage
from app.storage.objects import StoredObject as StoredObject
from app.storage.s3 import S3Storage


class Storage(Protocol):
    """Where uploaded bytes are kept: a local folder, the database or an S3 bucket."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Store the bytes under the key."""
        ...

    def get(self, key: str) -> bytes | None:
        """Return the bytes for the key, or None when there are none."""
        ...

    def exists(self, key: str) -> bool:
        """True when something is stored under the key."""
        ...

    def delete(self, key: str) -> None:
        """Remove what is stored under the key, if anything."""
        ...

    def objects(self, folder: str) -> Iterable[StoredObject]:
        """Everything whose key is directly in this folder, in no particular order."""
        ...

    def stored_at(self, key: str) -> datetime | None:
        """When the bytes under the key were last written (UTC), or None when there are none."""
        ...

    def delete_older(self, key: str, before: datetime) -> bool:
        """Remove the key unless its bytes were written at or after this moment; True when it was removed."""
        ...

    def check(self) -> None:
        """Raise StorageUnavailableError when the storage cannot be used right now."""
        ...


def build_storage(settings: Settings, session_factory: Callable[[], Session]) -> Storage:
    """Return the storage chosen by STORAGE_BACKEND; the database backend opens its sessions from session_factory."""
    if settings.storage.backend == "s3":
        return S3Storage(
            bucket=settings.storage.s3_bucket,
            endpoint_url=settings.storage.s3_endpoint_url or None,
            access_key=settings.storage.s3_access_key_id,
            secret_key=settings.storage.s3_secret_access_key,
            region=settings.storage.s3_region,
        )
    if settings.storage.backend == "database":
        return DatabaseStorage(session_factory)
    return LocalStorage(settings.storage.upload_dir)
