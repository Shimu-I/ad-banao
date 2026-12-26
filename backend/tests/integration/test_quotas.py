"""Daily allowances for AI work (docs/testing: UT-QUOTA-001, IT-QUOTA-001; P3-09), counted in ai_usage."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.core.errors import QuotaExceededError
from app.db.models import AiUsage, User
from app.db.session import Base, make_engine, make_sessionmaker
from app.domain.quotas import QuotaKind
from app.services.quotas import QuotaService
from app.services.uow import UnitOfWork, request_units
from tests.support.plugin import shared_engine

PAINT = QuotaKind.AI_BACKGROUND


def _quotas(db_session, limit):
    return QuotaService(request_units(db_session), Settings(_env_file=None, ai_background_daily_limit=limit))


def _rows(db_session):
    return db_session.execute(select(AiUsage.user_id, AiUsage.day, AiUsage.units).order_by(AiUsage.day)).all()


@pytest.fixture
def person(model_factories):
    return model_factories.UserFactory.create_sync().id


@pytest.mark.tc("UT-QUOTA-001")
def test_the_sixth_of_five_is_refused_until_one_is_given_back(db_session, person, clock):
    quotas = _quotas(db_session, 5)
    for _ in range(5):
        day = quotas.consume(person, PAINT)
    with pytest.raises(QuotaExceededError, match="You have made 5 AI backgrounds today") as refused:
        quotas.consume(person, PAINT)
    assert refused.value.retry_after == 24 * 3600  # the clock stands at midnight UTC

    quotas.refund(person, PAINT, day)

    quotas.consume(person, PAINT)
    with pytest.raises(QuotaExceededError):
        quotas.consume(person, PAINT)
    assert _rows(db_session) == [(person, day, 5)]


@pytest.mark.tc("UT-QUOTA-001")
def test_several_units_are_taken_together_or_not_at_all(db_session, person, clock):
    quotas = _quotas(db_session, 5)
    with pytest.raises(QuotaExceededError):
        quotas.consume(person, PAINT, 6)
    assert _rows(db_session) == []

    day = quotas.consume(person, PAINT, 3)
    with pytest.raises(QuotaExceededError):
        quotas.consume(person, PAINT, 3)
    quotas.consume(person, PAINT, 2)
    assert _rows(db_session) == [(person, day, 5)]

    for units in (0, -1):
        with pytest.raises(ValueError, match="at least one"):
            quotas.consume(person, PAINT, units)


@pytest.mark.tc("API-QUOTA-001")
def test_the_allowance_is_per_person_and_a_failed_try_is_given_back(db_session, model_factories, clock):
    first, second, third = (model_factories.UserFactory.create_sync().id for _ in range(3))
    quotas = _quotas(db_session, 2)
    today = quotas.consume(first, PAINT)
    quotas.consume(first, PAINT)
    with pytest.raises(QuotaExceededError, match="You have made 2 AI backgrounds today"):
        quotas.consume(first, PAINT)
    quotas.consume(second, PAINT)

    quotas.refund(first, PAINT, today)
    quotas.refund(third, PAINT, today)  # never took a turn

    quotas.consume(first, PAINT)
    assert sorted(row.units for row in _rows(db_session)) == [1, 2]


@pytest.mark.tc("API-QUOTA-001")
def test_yesterdays_turns_do_not_count_today(db_session, person, clock):
    quotas = _quotas(db_session, 1)
    yesterday = quotas.consume(person, PAINT)
    clock.shift(timedelta(days=1))

    today = quotas.consume(person, PAINT)
    quotas.refund(person, PAINT, yesterday)  # a try that failed after midnight goes back to the day it was taken

    assert _rows(db_session) == [(person, yesterday, 0), (person, today, 1)]


@pytest.mark.tc("UT-QUOTA-001")
def test_only_a_failure_gives_the_turn_back(db_session, person, clock):
    quotas = _quotas(db_session, 5)
    with quotas.turn(person, PAINT):
        pass
    with pytest.raises(OSError, match="disk"), quotas.turn(person, PAINT):
        raise OSError("disk")

    assert [row.units for row in _rows(db_session)] == [1]


@pytest.mark.tc("IT-QUOTA-001")
def test_twenty_parallel_tries_get_exactly_the_five_there_are(tmp_path):
    engine = shared_engine()
    if engine.dialect.name == "sqlite":  # the shared one is a single connection; a file gives every thread its own
        engine = make_engine(f"sqlite:///{(tmp_path / 'quota.db').as_posix()}")
    Base.metadata.create_all(bind=engine)
    sessions = make_sessionmaker(engine)
    with sessions() as session:
        user = User(email="parallel-quota@example.com", display_name="Parallel")
        session.add(user)
        session.commit()
        user_id = user.id
    quotas = QuotaService(lambda: UnitOfWork(sessions), Settings(_env_file=None, ai_background_daily_limit=5))

    def consume(_):
        try:
            quotas.consume(user_id, PAINT)
        except QuotaExceededError:
            return False
        return True

    try:
        with ThreadPoolExecutor(8) as pool:
            assert sum(pool.map(consume, range(20))) == 5
        with sessions() as session:
            assert session.scalars(select(AiUsage.units).where(AiUsage.user_id == user_id)).all() == [5]
    finally:
        with sessions() as cleanup:
            cleanup.delete(cleanup.get_one(User, user_id))  # its usage goes with it
            cleanup.commit()


@pytest.mark.tc("IT-DB-003")
@pytest.mark.parametrize("wrong", [{"units": -1}, {"kind": "something"}])
def test_the_database_refuses_a_wrong_count_or_kind(db_session, person, wrong):
    db_session.add(AiUsage(**({"user_id": person, "day": date(2026, 1, 1), "kind": PAINT, "units": 1} | wrong)))
    with pytest.raises(IntegrityError):
        db_session.flush()
