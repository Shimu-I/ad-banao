"""Copies the pictures kept in the database to the bucket (P7-01, `python -m app.cli copy-files`).

Nothing is deleted from the database, and running it again is safe: what the bucket already has is only checked. So it
can run once before the switch to STORAGE_BACKEND=s3, and once after it for photos uploaded in between.
"""

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from app.domain.images import ImageRejected, inspect_image
from app.repositories import FileRepository
from app.services.uow import UnitOfWork
from app.storage import DatabaseStorage, Storage

SHA256_NAME = re.compile(r"[0-9a-f]{64}")


@dataclass
class CopyReport:
    """What one copy did."""

    copied: int = 0
    present: int = 0
    described: int = 0
    """Rows of `files` whose empty size, dimensions or hash were filled in."""
    damaged: list[str] = field(default_factory=list)
    """Keys whose bytes in the database are not the ones the key was made from; they are not copied."""
    unverified: list[str] = field(default_factory=list)
    """Keys that the bucket gave back with other bytes, or not at all, right after they were written."""

    @property
    def complete(self) -> bool:
        """True when every picture is in the bucket, byte for byte."""
        return not self.damaged and not self.unverified


class FileCopy:
    """Copies picture by picture, so only one is in memory. No storage is called inside a transaction."""

    def __init__(self, units: Callable[[], UnitOfWork], source: DatabaseStorage, target: Storage) -> None:
        """Keep the source of units of work and the two storages."""
        self._units = units
        self._source = source
        self._target = target

    def run(self) -> CopyReport:
        """Copy what the bucket lacks, and compare the SHA-256 of everything with what the bucket gives back."""
        report = CopyReport()
        for key, content_type in self._source.listing():
            data = self._source.get(key)
            if data is None:  # deleted since the list was read
                continue
            sha256 = hashlib.sha256(data).hexdigest()
            name = PurePosixPath(key).stem
            if SHA256_NAME.fullmatch(name) and name != sha256:
                report.damaged.append(key)
                continue
            if self._holds(key, sha256):
                report.present += 1
            else:
                self._target.put(key, data, content_type)
                if not self._holds(key, sha256):
                    report.unverified.append(key)
                    continue
                report.copied += 1
            report.described += self._describe(key, data, sha256)
        return report

    def _holds(self, key: str, sha256: str) -> bool:
        data = self._target.get(key)
        return data is not None and hashlib.sha256(data).hexdigest() == sha256

    def _describe(self, key: str, data: bytes, sha256: str) -> int:
        """Fill what the rows of this picture do not say yet; those from before P3-05 were made without the bytes."""
        with self._units() as uow:
            if not FileRepository(uow.session).lacks_facts(key):
                return 0
        facts: dict[str, str | int] = {"sha256": sha256, "byte_size": len(data)}
        try:
            info = inspect_image(data)
        except ImageRejected:  # stored under older rules; its dimensions stay unknown
            pass
        else:
            facts |= {"width": info.width, "height": info.height}
        with self._units() as uow:
            filled = FileRepository(uow.session).fill_facts(key, facts)
            uow.commit()
        return filled
