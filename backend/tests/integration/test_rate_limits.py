"""Rate limits (docs/testing: UT-RATE-001, IT-RATE-001; P2-09): fixed windows counted in the database."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.core.errors import RateLimitedError
from app.db.models import ActivityEvent, RateLimitBucket
from app.db.session import Base, make_engine, make_sessionmaker
from app.domain.rate_limits import Caller, Limit, Rate, network_of
from app.repositories import RateLimitRepository
from app.services.activity_log import activity_log
from app.services.rate_limits import RateLimiter
from app.services.uow import UnitOfWork, request_units
from tests.support.plugin import shared_engine

FIVE_MINUTES = timedelta(minutes=5)
LIMIT = Limit("test:door", per_ip=Rate(10, FIVE_MINUTES), per_account=Rate(5, FIVE_MINUTES))


def _limiter(db_session):
    return RateLimiter(request_units(db_session, activity_log(db_session)))


@pytest.mark.tc("UT-RATE-001")
def test_the_eleventh_hit_is_refused_until_the_next_window(db_session, clock):
    limiter = _limiter(db_session)
    clock.shift(timedelta(seconds=60))
    for _ in range(10):
        limiter.hit(LIMIT, Caller("203.0.113.7"))

    with pytest.raises(RateLimitedError) as refused:
        limiter.hit(LIMIT, Caller("203.0.113.7"))
    assert refused.value.retry_after == 240  # what is left of the window
    assert "240 seconds" in refused.value.message

    limiter.hit(LIMIT, Caller("203.0.113.8"))  # someone else is not affected
    clock.shift(timedelta(seconds=240))
    limiter.hit(LIMIT, Caller("203.0.113.7"))


@pytest.mark.tc("UT-RATE-001")
def test_a_blocked_address_cannot_use_up_someone_elses_account_limit(db_session, clock):
    limiter = _limiter(db_session)
    for number in range(10):
        limiter.hit(LIMIT, Caller("203.0.113.7", f"other-{number}"))
    for _ in range(20):
        with pytest.raises(RateLimitedError):
            limiter.hit(LIMIT, Caller("203.0.113.7", "victim@example.com"))

    limiter.hit(LIMIT, Caller("198.51.100.1", "victim@example.com"))


@pytest.mark.tc("UT-RATE-001")
def test_one_activity_line_a_window_and_no_address_or_email_is_stored(db_session, clock):
    limiter = _limiter(db_session)
    for _ in range(5):
        limiter.hit(LIMIT, Caller("203.0.113.7", "victim@example.com"))
    for _ in range(3):
        with pytest.raises(RateLimitedError):
            limiter.hit(LIMIT, Caller("203.0.113.7", "victim@example.com"))

    lines = db_session.scalars(select(ActivityEvent).where(ActivityEvent.event_type == "rate_limited")).all()
    assert [line.detail for line in lines] == ["test:door, one account"]
    stored = " ".join(db_session.scalars(select(RateLimitBucket.bucket)))
    assert "203.0.113.7" not in stored
    assert "victim" not in stored


@pytest.mark.tc("UT-RATE-001")
def test_buckets_older_than_a_day_are_deleted(db_session, clock):
    limiter = _limiter(db_session)
    limiter.hit(LIMIT, Caller("203.0.113.7"))
    clock.shift(timedelta(days=1, minutes=10))
    limiter.hit(LIMIT, Caller("203.0.113.8"))

    assert db_session.scalar(select(func.count()).select_from(RateLimitBucket)) == 1


@pytest.mark.tc("UT-RATE-001")
@pytest.mark.parametrize(
    ("address", "network"),
    [
        ("203.0.113.7", "203.0.113.7"),
        ("2001:db8:1:2:aaaa::1", "2001:db8:1:2::/64"),  # one home or phone owns the whole /64
        ("::ffff:203.0.113.7", "203.0.113.7"),
        ("testclient", "testclient"),
    ],
)
def test_who_counts_as_one_address(address, network):
    assert network_of(address) == network


@pytest.mark.tc("IT-RATE-001")
def test_parallel_hits_are_all_counted(tmp_path):
    engine = shared_engine()
    if engine.dialect.name == "sqlite":  # the shared one is a single connection; a file gives every thread its own
        engine = make_engine(f"sqlite:///{(tmp_path / 'hits.db').as_posix()}")
    Base.metadata.create_all(bind=engine)
    sessions = make_sessionmaker(engine)
    window = datetime(2026, 1, 1, tzinfo=UTC)

    def hit(_):
        with UnitOfWork(sessions) as uow:
            count = RateLimitRepository(uow.session).hit("parallel-test", window)
            uow.commit()
            return count

    try:
        with ThreadPoolExecutor(8) as pool:
            counts = list(pool.map(hit, range(80)))
        assert sorted(counts) == list(range(1, 81))
    finally:
        with sessions() as cleanup:
            cleanup.delete(cleanup.get(RateLimitBucket, ("parallel-test", window)))
            cleanup.commit()
