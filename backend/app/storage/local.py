"""Storage in a local folder, for development."""

import os
import tempfile
from pathlib import Path

from app.storage.errors import StorageUnavailableError
from app.storage.keys import check_key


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

    def check(self) -> None:
        """Raise StorageUnavailableError unless files can be written to the folder."""
        try:
            self.root.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageUnavailableError("the upload folder cannot be made") from exc
        if not os.access(self.root, os.W_OK):
            raise StorageUnavailableError("the upload folder cannot be written to")
