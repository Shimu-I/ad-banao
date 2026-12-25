"""The job queue and worker (docs/testing: UT-JOB-001, IT-JOB-001, IT-JOB-002; P2-08)."""

from contextlib import nullcontext
from datetime import timedelta

import pytest
from sqlalchemy import delete

from app.core.errors import ConflictError
from app.db.models import Job, User
from app.db.session import Base, make_sessionmaker
from app.domain.jobs import STALE_AFTER, JobKind, JobStatus
from app.jobs.queue import JobQueue
from app.jobs.worker import JobWorker
from tests.support.plugin import shared_engine


def _queued(session, user_id: int, count: int = 1) -> list[int]:
    queue = JobQueue(session)
    jobs = [queue.enqueue(user_id, JobKind.AD_RENDER, {"n": n}) for n in range(count)]
    session.commit()
    return [job.id for job in jobs]


def _worker(session, handle) -> JobWorker:
    return JobWorker(lambda: nullcontext(session), handle)


@pytest.mark.tc("UT-JOB-001")
def test_a_failing_job_is_tried_three_times_with_growing_waits(db_session, model_factories, clock):
    (job_id,) = _queued(db_session, model_factories.UserFactory.create_sync().id)

    def broken(_job):
        raise RuntimeError("the renderer fell over")

    worker = _worker(db_session, broken)
    waits = []
    while worker.run_next():
        job = db_session.get(Job, job_id)
        if job.status == JobStatus.QUEUED:
            wait = job.run_after.replace(tzinfo=None) - job.heartbeat_at.replace(tzinfo=None)
            waits.append(wait.total_seconds())
            clock.shift(wait - timedelta(seconds=1))
            assert worker.run_next() is False  # not before its time
            clock.shift(timedelta(seconds=1))

    job = db_session.get(Job, job_id)
    assert (job.attempts, job.status, waits) == (3, JobStatus.FAILED, [30, 120])
    assert job.error["code"] == "internal_error"
    assert "renderer" not in str(job.error)  # the person never sees the inside of a crash


@pytest.mark.tc("UT-JOB-001")
def test_a_refusal_the_person_must_act_on_is_final(db_session, model_factories):
    (job_id,) = _queued(db_session, model_factories.UserFactory.create_sync().id)

    def refuse(_job):
        raise ConflictError("This ad was changed", code="changed")

    assert _worker(db_session, refuse).run_next() is True

    job = db_session.get(Job, job_id)
    assert (job.status, job.attempts) == (JobStatus.FAILED, 1)
    assert job.error == {
        "status": 409,
        "code": "changed",
        "detail": {"code": "changed", "message": "This ad was changed"},
    }


@pytest.mark.tc("IT-JOB-001")
def test_two_workers_never_claim_the_same_job():
    """On PostgreSQL both workers hold their claims in open transactions, so only SKIP LOCKED keeps them apart."""
    engine = shared_engine()
    Base.metadata.create_all(bind=engine)
    sessions = make_sessionmaker(engine)
    overlapping = engine.dialect.name == "postgresql"
    with sessions() as setup:
        user = User(email="two-workers@example.test", password_hash="x", display_name="Two")
        setup.add(user)
        setup.commit()
        user_id, expected = user.id, _queued(setup, user.id, 10)
    try:
        with sessions() as first, sessions() as second:
            claimed = []
            for _ in range(5):
                for session in (first, second):
                    claimed.append(JobQueue(session).claim().id)
                    if not overlapping:  # in-memory SQLite is one connection: one worker at a time
                        session.commit()
            assert JobQueue(first).claim() is None
            first.commit()
            second.commit()
        assert sorted(claimed) == expected
    finally:
        with sessions() as cleanup:
            cleanup.execute(delete(Job).where(Job.user_id == user_id))
            cleanup.execute(delete(User).where(User.id == user_id))
            cleanup.commit()


@pytest.mark.tc("IT-JOB-002")
def test_a_job_whose_worker_died_is_reclaimed_and_retried(db_session, model_factories, clock):
    (job_id,) = _queued(db_session, model_factories.UserFactory.create_sync().id)
    dead = JobQueue(db_session).claim()
    db_session.commit()
    worker = _worker(db_session, lambda job: {"attempt": job.attempts})

    clock.shift(STALE_AFTER)
    assert worker.run_next() is False  # exactly five minutes: it may still be alive
    clock.shift(timedelta(seconds=1))
    assert worker.run_next() is True

    job = db_session.get(Job, job_id)
    assert (job.status, job.attempts, job.result) == (JobStatus.SUCCEEDED, 2, {"attempt": 2})
    # The first worker comes back too late: its answer is not taken.
    assert JobQueue(db_session).succeed(dead, {"attempt": 1}) is False
    assert job.result == {"attempt": 2}


@pytest.mark.tc("IT-JOB-002")
def test_a_job_that_keeps_killing_its_worker_is_given_up(db_session, model_factories, clock):
    (job_id,) = _queued(db_session, model_factories.UserFactory.create_sync().id)
    for _ in range(3):
        assert JobQueue(db_session).claim().id == job_id
        db_session.commit()
        clock.shift(STALE_AFTER + timedelta(seconds=1))

    assert JobQueue(db_session).claim() is None
    assert db_session.get(Job, job_id).status == JobStatus.FAILED


@pytest.mark.tc("UT-JOB-001")
def test_a_job_kind_this_version_does_not_know_fails_without_blocking_the_queue(db_session, model_factories, clock):
    unknown, known = _queued(db_session, model_factories.UserFactory.create_sync().id, 2)
    db_session.get(Job, unknown).kind = "ad.from_the_future"
    db_session.commit()

    def handle(job):
        if job.kind not in list(JobKind):
            raise ValueError(job.kind)
        return {}

    worker = _worker(db_session, handle)
    assert worker.run_next()
    assert worker.run_next()

    assert db_session.get(Job, unknown).status == JobStatus.QUEUED
    assert db_session.get(Job, known).status == JobStatus.SUCCEEDED


@pytest.mark.tc("IT-JOB-001")
def test_the_worker_thread_runs_what_is_queued_and_stops(db_session, model_factories):
    import threading

    done = threading.Event()
    (job_id,) = _queued(db_session, model_factories.UserFactory.create_sync().id)

    def handle(_job):
        done.set()
        return {}

    worker = _worker(db_session, handle)
    worker.start()
    assert done.wait(5)
    worker.stop()

    assert worker.running is False
    assert db_session.get(Job, job_id).status == JobStatus.SUCCEEDED
