"""Where uploaded files live: local disk (development), the app database (no extra account) or an S3 bucket.

The database stores only a *key* such as ``products/<sha256>.jpg``. The same key works with every backend,
so moving to a bucket changes no database rows.
"""

from collections.abc import Callable, Iterable
from datetime import datetime
from typing import Protocol

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.storage.database import DatabaseStorage as DatabaseStorage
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

    def link(self, key: str) -> str | None:
        """A web address from which a browser can read the key for a few minutes; None when the app must serve it."""
        ...

    def check(self) -> None:
        """Raise StorageUnavailableError when the storage cannot be used right now."""
        ...


def build_bucket(settings: Settings) -> S3Storage:
    """The bucket that the STORAGE_S3_* settings name, whichever storage the app uses now."""
    chosen = settings.storage
    return S3Storage(
        bucket=chosen.s3_bucket,
        endpoint_url=chosen.s3_endpoint_url or None,
        access_key=chosen.s3_access_key_id,
        secret_key=chosen.s3_secret_access_key,
        region=chosen.s3_region,
        path_style=chosen.s3_path_style,
    )


def build_storage(settings: Settings, session_factory: Callable[[], Session]) -> Storage:
    """Return the storage chosen by STORAGE_BACKEND; the database backend opens its sessions from session_factory."""
    if settings.storage.backend == "s3":
        return build_bucket(settings)
    if settings.storage.backend == "database":
        return DatabaseStorage(session_factory)
    return LocalStorage(settings.storage.upload_dir)
