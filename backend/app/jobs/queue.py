"""The jobs table as a queue: enqueue, claim, heartbeat, finish. Callers commit.

A claim is one row locked with FOR UPDATE SKIP LOCKED, so two workers never take the same job. Every claim gets its own
token (`locked_by`): a worker that was silent for so long that its job was given to another can no longer change it.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, delete, or_, select, update
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app.db.models import Job
from app.domain.jobs import (
    KEEP_FINISHED,
    MAX_ATTEMPTS,
    STALE_AFTER,
    JobKind,
    JobStatus,
    SystemJobKind,
    may_start,
    not_queued_since,
    retry_wait,
)
from app.domain.sentences import say, words_of
from app.repositories.base import Repository

_CRASHED = say("server.job_error")
INTERNAL_ERROR: dict[str, Any] = {
    "status": 500,
    "code": "internal_error",
    "message": _CRASHED,
    "details": None,
    "words": words_of(_CRASHED),
}
"""What the person is told when a job crashed; the log has the rest."""


@dataclass(frozen=True)
class ClaimedJob:
    """A job this worker holds, as plain values that outlive the transaction."""

    id: int
    user_id: int | None  # None for the app's own work
    kind: str  # a JobKind or SystemJobKind, or one that only a newer version of the app knows
    payload: dict[str, Any]
    attempts: int
    token: str


class JobQueue(Repository[Job]):
    """The queue, on the caller's session."""

    def __init__(self, session: Session) -> None:
        """Bind to a session."""
        super().__init__(session, Job)

    def enqueue(self, user_id: int, kind: JobKind, payload: dict[str, Any], *, max_attempts: int = MAX_ATTEMPTS) -> Job:
        """Add a job to run as soon as possible, and forget this person's old finished ones."""
        now = datetime.now(UTC)
        self.session.execute(
            delete(Job).where(Job.user_id == user_id, Job.finished_at < now - KEEP_FINISHED),
        )
        job = Job(user_id=user_id, kind=kind, payload=payload, max_attempts=max_attempts, run_after=now)
        job.status = JobStatus.QUEUED
        return self.add(job)

    def enqueue_daily(self, kind: SystemJobKind) -> bool:
        """Add the app's own daily job unless one waits, runs, or had its turn already; True when it was added."""
        now = datetime.now(UTC)
        own = and_(Job.user_id.is_(None), Job.kind == kind)
        self.session.execute(delete(Job).where(own, Job.finished_at < now - KEEP_FINISHED))
        since = not_queued_since(kind, now)
        if not may_start(kind, now) or self.session.scalar(select(Job.id).where(own, Job.created_at > since).limit(1)):
            return False
        dialect = postgresql if self.session.get_bind().dialect.name == "postgresql" else sqlite
        new = dialect.insert(Job).values(kind=kind, payload={}, run_after=now)
        return self.session.scalar(new.on_conflict_do_nothing().returning(Job.id)) is not None

    def person_waits(self) -> bool:
        """Whether a job that a person asked for could start now."""
        due = Job.user_id.is_not(None), Job.status == JobStatus.QUEUED, Job.run_after <= datetime.now(UTC)
        return self.session.scalar(select(Job.id).where(*due).limit(1)) is not None

    def get_owned(self, user_id: int, job_id: int) -> Job | None:
        """The job if this person asked for it, else None."""
        return self.session.scalar(select(Job).where(Job.id == job_id, Job.user_id == user_id))

    def claim(self, job_id: int | None = None) -> ClaimedJob | None:
        """Take the job that has been due the longest (or only the named one); None when nothing is due.

        A running job whose worker went silent counts as due. One that has used all its attempts is failed instead, so
        a job that kills its worker does not do so for ever.
        """
        now = datetime.now(UTC)
        due = or_(
            and_(Job.status == JobStatus.QUEUED, Job.run_after <= now),
            and_(Job.status == JobStatus.RUNNING, Job.heartbeat_at < now - STALE_AFTER),
        )
        stmt = select(Job).where(due).order_by(Job.run_after, Job.id).limit(1).with_for_update(skip_locked=True)
        if job_id is not None:
            stmt = stmt.where(Job.id == job_id)
        while (job := self.session.scalar(stmt)) is not None:
            if job.attempts < job.max_attempts:
                return self._take(job, now)
            _close(job, JobStatus.FAILED, now, error=INTERNAL_ERROR)
            self.session.flush()
        return None

    def heartbeat(self, claimed: ClaimedJob) -> None:
        """Say that the job is still being worked on."""
        self.session.execute(
            update(Job)
            .where(Job.id == claimed.id, Job.locked_by == claimed.token)
            .values(heartbeat_at=datetime.now(UTC))
        )

    def succeed(self, claimed: ClaimedJob, result: dict[str, Any]) -> bool:
        """Store the result; False when the job is no longer this worker's."""
        job = self._held(claimed)
        if job is None:
            return False
        _close(job, JobStatus.SUCCEEDED, datetime.now(UTC), result=result)
        self.session.flush()
        return True

    def refuse(self, claimed: ClaimedJob, error: dict[str, Any]) -> bool:
        """End the job with an error that trying again would not change; False when it is no longer this worker's."""
        job = self._held(claimed)
        if job is None:
            return False
        _close(job, JobStatus.FAILED, datetime.now(UTC), error=error)
        self.session.flush()
        return True

    def retry_later(self, claimed: ClaimedJob) -> bool:
        """Put a crashed job back with a growing wait, or fail it after its last attempt."""
        job = self._held(claimed)
        if job is None:
            return False
        wait = retry_wait(job.attempts, job.max_attempts)
        if wait is None:
            return self.refuse(claimed, INTERNAL_ERROR)
        now = datetime.now(UTC)
        job.status, job.locked_by = JobStatus.QUEUED, None
        job.heartbeat_at, job.run_after = now, now + wait
        self.session.flush()
        return True

    def _take(self, job: Job, now: datetime) -> ClaimedJob:
        token = uuid.uuid4().hex
        job.status, job.locked_by, job.heartbeat_at = JobStatus.RUNNING, token, now
        job.attempts += 1
        self.session.flush()
        return ClaimedJob(job.id, job.user_id, job.kind, dict(job.payload), job.attempts, token)

    def _held(self, claimed: ClaimedJob) -> Job | None:
        """The row, locked and read again, while the claim still stands."""
        return self.session.scalar(
            select(Job)
            .where(Job.id == claimed.id, Job.locked_by == claimed.token)
            .with_for_update()
            .execution_options(populate_existing=True)
        )


def _close(
    job: Job,
    status: JobStatus,
    now: datetime,
    *,
    result: dict[str, Any] | None = None,
    error: dict[str, Any] | None = None,
) -> None:
    job.status, job.locked_by, job.finished_at = status, None, now
    job.result, job.error = result, error
