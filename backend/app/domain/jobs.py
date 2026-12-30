"""The rules of the job queue (ADR 0012): kinds, states, retry waits and when a silent worker counts as dead."""

from datetime import timedelta
from enum import StrEnum

MAX_ATTEMPTS = 3
STALE_AFTER = timedelta(minutes=5)
"""A running job whose worker has been silent for longer than this is taken over."""

KEEP_FINISHED = timedelta(days=7)
"""Finished jobs older than this are deleted: they hold the words a person typed and nobody polls them any more."""

DAILY = timedelta(days=1)
"""How long after one daily job was queued the next one of its kind may be."""

_FIRST_WAIT_SECONDS = 30
_WAIT_GROWTH = 4


class JobKind(StrEnum):
    """What a job does."""

    AD_GENERATE_COPY = "ad.generate_copy"
    AD_AI_BACKGROUND = "ad.ai_background"
    AD_RENDER = "ad.render"


class SystemJobKind(StrEnum):
    """What a job does that no person asked for; it is never shown through the API."""

    FILES_GC = "files.gc"


class JobStatus(StrEnum):
    """Where a job stands."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


def retry_wait(attempts: int, max_attempts: int) -> timedelta | None:
    """How long to wait after a failed attempt (30 s, then 120 s, ...), or None when no attempt is left.

    Args:
        attempts: Attempts made so far, the failed one included.
        max_attempts: Attempts allowed in all.
    """
    if attempts >= max_attempts:
        return None
    return timedelta(seconds=_FIRST_WAIT_SECONDS * _WAIT_GROWTH ** (attempts - 1))
