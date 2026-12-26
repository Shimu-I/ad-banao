"""Storage in a local folder, for development."""

import os
import tempfile
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from app.storage.errors import StorageUnavailableError
from app.storage.keys import check_key
from app.storage.objects import StoredObject


class LocalStorage:
    """Keeps files under one folder on this computer."""

    def __init__(self, root: "str | Path") -> None:
        """Use (and create) the folder at root."""
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        return self.root / check_key(key)

    def put(self, key: str, data: bytes, content_type: str = "") -> None:
        """Write the bytes to the key's file, replacing it atomically."""
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=target.parent, suffix=".part")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.replace(tmp_name, target)  # atomic: readers never see half a file
        except BaseException:
            Path(tmp_name).unlink(missing_ok=True)
            raise

    def get(self, key: str) -> bytes | None:
        """Return the file's bytes, or None."""
        path = self._path(key)
        return path.read_bytes() if path.is_file() else None

    def exists(self, key: str) -> bool:
        """True when the key's file exists."""
        return self._path(key).is_file()

    def delete(self, key: str) -> None:
        """Remove the key's file, if present."""
        self._path(key).unlink(missing_ok=True)

    def objects(self, folder: str) -> Iterator[StoredObject]:
        """Every file in the folder, half-written ones of a crashed upload included."""
        parent = self.root / folder
        for path in parent.iterdir() if parent.is_dir() else ():
            key = f"{folder}/{path.name}"
            try:
                found = path.stat()
            except FileNotFoundError:  # deleted since the folder was read
                continue
            if path.is_file():
                yield StoredObject(key, datetime.fromtimestamp(found.st_mtime, UTC), found.st_size)

    def stored_at(self, key: str) -> datetime | None:
        """When the file was last written, or None."""
        try:
            return datetime.fromtimestamp(self._path(key).stat().st_mtime, UTC)
        except FileNotFoundError:
            return None

    def delete_older(self, key: str, before: datetime) -> bool:
        """Remove the file if it was written before the moment."""
        stored_at = self.stored_at(key)
        if stored_at is None or stored_at >= before:
            return False
        self.delete(key)
        return True

    def link(self, key: str) -> None:
        """No address of its own: the app serves the bytes."""

    def check(self) -> None:
        """Raise StorageUnavailableError unless files can be written to the folder."""
        try:
            self.root.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageUnavailableError("the upload folder cannot be made") from exc
        if not os.access(self.root, os.W_OK):
            raise StorageUnavailableError("the upload folder cannot be written to")
