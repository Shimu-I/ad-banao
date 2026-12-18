"""Where uploaded files live: local disk (development), the app database (no extra account) or an S3 bucket.

The database stores only a *key* such as ``products/<sha256>.jpg``. The same key works with both backends,
so moving from disk to a bucket changes no database rows.
"""

from functools import lru_cache
from typing import Protocol

from app.core.config import Settings, get_settings
from app.storage.database import DatabaseStorage
from app.storage.local import LocalStorage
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


def build_storage(settings: Settings) -> Storage:
    """Return the storage chosen by STORAGE_BACKEND."""
    if settings.storage_backend == "s3":
        return S3Storage(
            bucket=settings.s3_bucket,
            endpoint_url=settings.s3_endpoint_url or None,
            access_key=settings.s3_access_key_id,
            secret_key=settings.s3_secret_access_key,
            region=settings.s3_region,
        )
    if settings.storage_backend == "database":
        from app.db.session import SessionLocal

        return DatabaseStorage(SessionLocal)
    return LocalStorage(settings.upload_dir)


@lru_cache
def get_storage() -> Storage:
    """Return the app's storage, built once from the settings."""
    return build_storage(get_settings())
