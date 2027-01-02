"""The job worker: one daemon thread that runs queued jobs one at a time (ADR 0012: 512 MB leaves room for one).

The handler runs with no transaction open here. A second, short-lived thread keeps the heartbeat while it runs, so a
slow job is told apart from a dead worker.
"""

import logging
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import AbstractContextManager, contextmanager
from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.request_context import request_id_var
from app.domain.jobs import SystemJobKind
from app.jobs.queue import ClaimedJob, JobQueue

Sessions = Callable[[], AbstractContextManager[Session]]
"""Opens a session for one short transaction."""

Handler = Callable[[ClaimedJob], dict[str, Any]]
"""Does a job's work and returns its result; an AppError is a final refusal, any other exception is tried again."""

HEARTBEAT_SECONDS = 30.0
IDLE_SECONDS = 15.0  # new jobs wake the worker at once; this is for retries and jobs another instance left behind
DAILY_CHECK_SECONDS = 3600.0  # how often to ask whether a daily job is due; also at every start
STOP_SECONDS = 20.0  # hosts give a stopping container about 30 s

log = logging.getLogger(__name__)


class JobWorker:
    """Runs jobs from the queue, either in its own thread (`start`) or one by one for the caller (`run_next`).

    Args:
        sessions: Opens the worker's own short transactions.
        handle: Does the work of one job.
        daily: The app's own jobs that the thread queues once a day.
    """

    def __init__(self, sessions: Sessions, handle: Handler, daily: Sequence[SystemJobKind] = ()) -> None:
        """Keep the session source and the handler; nothing runs until start or run_next."""
        self._sessions = sessions
        self._handle = handle
        self._daily = daily
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        """Whether the thread is alive."""
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        """Start the thread."""
        self._thread = threading.Thread(target=self._loop, name="job-worker", daemon=True)
        self._thread.start()

    def wake(self) -> None:
        """Look for work now instead of at the next idle check."""
        self._wake.set()

    def stop(self) -> None:
        """Take no more jobs and wait for the current one; if that takes too long, another worker reclaims it."""
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(STOP_SECONDS)
            if self._thread.is_alive():
                log.warning("job worker: still busy at shutdown; the job will be reclaimed")

    def queue_daily(self) -> None:
        """Queue the daily jobs that are due; another server may have done it already."""
        with self._sessions() as session:
            for kind in self._daily:
                JobQueue(session).enqueue_daily(kind)
            session.commit()

    def run_next(self, job_id: int | None = None) -> bool:
        """Run one due job (or only the named one) to its end; False when there was none."""
        with self._sessions() as session:
            claimed = JobQueue(session).claim(job_id)
            session.commit()
        if claimed is None:
            return False
        log.info("job %d %s: attempt %d", claimed.id, claimed.kind, claimed.attempts)
        with self._sessions() as session:
            finish = self._attempt(claimed)
            if not finish(JobQueue(session)):
                log.warning("job %d: finished after another worker had taken it over", claimed.id)
            session.commit()
        return True

    def _attempt(self, claimed: ClaimedJob) -> Callable[[JobQueue], bool]:
        """Do the work and return how to record its outcome."""
        try:
            with self._alive(claimed):
                result = self._handle(claimed)
        except AppError as exc:
            error = {"status": exc.status, "code": exc.code, "message": exc.message, "details": exc.details}
            if exc.words:
                error["words"] = exc.words
            log.info("job %d: refused (%s)", claimed.id, exc.code)
            return lambda queue: queue.refuse(claimed, error)
        except Exception as exc:  # whatever broke, the next job must still run
            log.exception("job %d: attempt %d crashed (%s)", claimed.id, claimed.attempts, type(exc).__name__)
            return lambda queue: queue.retry_later(claimed)
        return lambda queue: queue.succeed(claimed, result)

    @contextmanager
    def _alive(self, claimed: ClaimedJob) -> Iterator[None]:
        """Keep the job's heartbeat fresh while the block runs."""
        done = threading.Event()

        def beat() -> None:
            while not done.wait(HEARTBEAT_SECONDS):
                try:
                    with self._sessions() as session:
                        JobQueue(session).heartbeat(claimed)
                        session.commit()
                except SQLAlchemyError:
                    log.exception("job %d: heartbeat failed", claimed.id)

        thread = threading.Thread(target=beat, name="job-heartbeat", daemon=True)
        thread.start()
        try:
            yield
        finally:
            done.set()
            thread.join()

    def _loop(self) -> None:
        request_id_var.set("job-worker")
        next_daily = time.monotonic()
        while not self._stop.is_set():
            self._wake.clear()  # before looking, so a job queued during the look wakes us again
            try:
                if time.monotonic() >= next_daily:
                    self.queue_daily()
                    next_daily = time.monotonic() + DAILY_CHECK_SECONDS
                worked = self.run_next()
            except SQLAlchemyError:
                log.exception("job worker: the database did not answer")
                worked = False
            if not worked and not self._stop.is_set():
                self._wake.wait(IDLE_SECONDS)
