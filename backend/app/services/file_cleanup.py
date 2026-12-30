"""FileCleanup: delete the stored pictures that nothing uses any more (P3-06, ADR 0029).

First the rows of `files` that were marked as deleted a week ago, then every stored object older than a day that no row
and no ad names. The second step also removes the bytes of the first, so a picture that several workspaces share goes
with its last row. A dry run counts the same things and deletes nothing.
"""

import logging
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from itertools import batched
from typing import Any

from app.domain.jobs import SystemJobKind
from app.jobs.queue import ClaimedJob
from app.jobs.worker import Handler
from app.repositories import UnusedFileRepository
from app.services.files import FOLDERS
from app.services.uow import UnitOfWork
from app.storage import Storage

DELETED_FOR = timedelta(days=7)
"""How long a row stays after it was marked as deleted."""

ORPHAN_AFTER = timedelta(days=1)
"""How old an object without a row must be. A younger one may belong to a change that is not saved yet."""

BATCH = 500

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CleanupReport:
    """What a run deleted or, when `deleted` is False, would have deleted."""

    deleted: bool
    rows: int
    objects_seen: int
    objects: int
    bytes: int


class FileCleanup:
    """Finds and deletes unused pictures. The storage is never called inside a transaction."""

    def __init__(self, units: Callable[[], UnitOfWork], storage: Storage) -> None:
        """Keep the source of units of work and the storage."""
        self._units = units
        self._storage = storage

    def run(self, *, delete: bool) -> CleanupReport:
        """Clean up once, or only count when delete is False; the numbers are logged either way."""
        now = datetime.now(UTC)
        gone = self._expired_rows(now - DELETED_FOR, delete=delete)
        before = now - ORPHAN_AFTER
        seen = objects = size = 0
        for folder in FOLDERS.values():  # a bucket may hold other things too
            for batch in batched(self._storage.objects(folder), BATCH):
                seen += len(batch)
                old = {found.key: found.size_bytes for found in batch if found.stored_at < before}
                for key in self._unused(old, gone):
                    if not delete or self._storage.delete_older(key, before):
                        objects += 1
                        size += old[key]
        report = CleanupReport(deleted=delete, rows=len(gone), objects_seen=seen, objects=objects, bytes=size)
        log.info(
            "file clean-up: deleted=%s rows=%d objects=%d bytes=%d objects_seen=%d",
            report.deleted,
            report.rows,
            report.objects,
            report.bytes,
            report.objects_seen,
        )
        return report

    def _expired_rows(self, before: datetime, *, delete: bool) -> list[int]:
        with self._units() as uow:
            files = UnusedFileRepository(uow.session)
            if not delete:
                return files.expired(before)
            gone = files.delete_expired(before)
            uow.commit()
            return gone

    def _unused(self, keys: dict[str, int], gone: list[int]) -> list[str]:
        if not keys:
            return []
        with self._units() as uow:
            named = UnusedFileRepository(uow.session).named(keys, gone)
        return [key for key in keys if key not in named]


def with_file_cleanup(cleanup: FileCleanup, otherwise: Handler, *, delete: bool) -> Handler:
    """A job handler that runs the clean-up for its own kind and gives every other job to otherwise."""

    def handle(job: ClaimedJob) -> dict[str, Any]:
        if job.kind == SystemJobKind.FILES_GC:
            return asdict(cleanup.run(delete=delete))
        return otherwise(job)

    return handle
