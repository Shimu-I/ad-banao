"""The AI router's daily budgets in the database (P5-08, ADR 0048): they survive a restart and hold for every copy.

The proposed cases are in docs/agent/P1-25-proposed-cases.md (IT-QUOTA-002 to 005, IT-DB-019).
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import delete, inspect, select
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.ai.router import AiRequest, AiRouter, AiTask
from app.ai.schemas import CopyReply
from app.core.config import Settings
from app.db.models import AiProviderUsage
from app.db.session import Base, make_engine, make_sessionmaker
from app.domain.generation import ProviderError, QuotaReachedError, generate_copy
from app.domain.grounding import Facts
from app.resources import build_resources
from app.services.provider_calls import ProviderCalls
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)
from tests.support.plugin import shared_engine

GOOD = '{"description": "A tote bag.", "headline": "Tote bag", "tagline": "Cotton", "cta": "Shop now"}'
ASK = AiRequest("write")
NOON = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
TODAY = NOON.date()


class Writer:
    """A provider that always answers, and does `during` while it is asked."""

    def __init__(self, name="a", during=None):
        self.name, self.asked, self.during = name, 0, during

    def complete(self, prompt):
        self.asked += 1
        if self.during:
            self.during()
        return GOOD


@pytest.fixture
def engine(tmp_path):
    """A database that keeps what is committed; the shared SQLite one is a single connection in memory."""
    shared = shared_engine()
    own = shared.dialect.name == "sqlite"
    used = make_engine(f"sqlite:///{(tmp_path / 'calls.db').as_posix()}") if own else shared
    Base.metadata.create_all(bind=used)
    yield used
    with make_sessionmaker(used)() as session:
        session.execute(delete(AiProviderUsage))
        session.commit()
    if own:
        used.dispose()


@pytest.fixture
def sessions(engine):
    return make_sessionmaker(engine)


def _router(sessions, *providers, budgets=None, now=NOON):
    return AiRouter({AiTask.COPY: providers}, budgets or {}, lambda: now, ProviderCalls(sessions))


def _rows(sessions):
    with sessions() as session:
        columns = AiProviderUsage.day, AiProviderUsage.provider, AiProviderUsage.calls
        return [tuple(row) for row in session.execute(select(*columns).order_by(*columns))]


def test_a_budget_survives_a_restart(sessions):
    writer = Writer()
    first = _router(sessions, writer, budgets={"a": 2})
    first.run(AiTask.COPY, ASK, CopyReply)
    first.run(AiTask.COPY, ASK, CopyReply)

    restarted = _router(sessions, writer, budgets={"a": 2})

    assert restarted.used_today("a") == 2
    with pytest.raises(ProviderError, match="a: today's limit of 2 calls is used up"):
        restarted.run(AiTask.COPY, ASK, CopyReply)
    assert writer.asked == 2
    assert _rows(sessions) == [(TODAY, "a", 2)]


def test_the_app_builds_its_router_on_the_database(engine, sessions):
    settings = Settings(_env_file=None, gemini_api_key="g", ai_gemini_daily_budget=1)
    assert ProviderCalls(sessions).take("gemini", datetime.now(UTC).date(), 1)

    resources = build_resources(settings, engine)

    assert resources.ai_router.used_today("gemini") == 1
    gemini = next(writer for writer in resources.providers if writer.name == "gemini")
    with pytest.raises(QuotaReachedError, match="limit of 1 calls"):  # refused before anything is sent
        gemini.complete("write")


def test_twenty_calls_from_two_copies_get_exactly_the_five_there_are(sessions):
    copies = ProviderCalls(sessions), ProviderCalls(sessions)

    with ThreadPoolExecutor(8) as pool:
        allowed = list(pool.map(lambda turn: copies[turn % 2].take("a", TODAY, 5), range(20)))

    assert sum(allowed) == 5
    assert _rows(sessions) == [(TODAY, "a", 5)]


def test_each_day_and_each_provider_has_its_own_count(sessions):
    a, b = Writer("a"), Writer("b")
    budgets = {"a": 1}  # b has no limit
    for now in (NOON, NOON, NOON + timedelta(days=1)):
        _router(sessions, a, b, budgets=budgets, now=now).run(AiTask.COPY, ASK, CopyReply)

    tomorrow = TODAY + timedelta(days=1)
    assert _rows(sessions) == [(TODAY, "a", 1), (TODAY, "b", 1), (tomorrow, "a", 1)]


def test_a_budget_of_nothing_counts_nothing(sessions):
    calls = ProviderCalls(sessions)

    assert not calls.take("a", TODAY, 0)
    assert calls.used("a", TODAY) == 0
    assert _rows(sessions) == []


def test_a_call_is_counted_before_it_is_made_and_holds_no_transaction(sessions):
    seen = []

    def look():
        seen.extend(_rows(sessions))
        assert ProviderCalls(sessions).take("other", TODAY, None)  # nothing keeps the table locked

    _router(sessions, Writer(during=look)).run(AiTask.COPY, ASK, CopyReply)

    assert seen == [(TODAY, "a", 1)]


def test_when_calls_cannot_be_counted_no_ai_is_asked_and_the_basic_text_is_used(sessions, engine, tmp_path):
    empty = make_engine(f"sqlite:///{(tmp_path / 'empty.db').as_posix()}")  # it has no tables
    writer = Writer()
    router = _router(make_sessionmaker(empty), writer)

    with pytest.raises(ProviderError, match="a: today's calls could not be counted"):
        router.run(AiTask.COPY, ASK, CopyReply)
    facts = Facts(name="Tote bag", price=None, original_price=None, currency="BDT", unit=None)
    assert generate_copy(facts, router.writers(AiTask.COPY, CopyReply)).source == "basic"

    assert writer.asked == 0
    empty.dispose()


def test_the_database_refuses_a_count_below_zero(db_session):
    db_session.add(AiProviderUsage(day=date(2026, 1, 1), provider="a", calls=-1))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_the_table_comes_goes_and_comes_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    for move, revision, there in (
        (command.upgrade, "0055", False),
        (command.upgrade, "0056", True),
        (command.downgrade, "0055", False),
        (command.upgrade, "head", True),
    ):
        move(config, revision)
        assert ("ai_provider_usage" in inspect(engine).get_table_names()) is there

    assert inspect(engine).get_pk_constraint("ai_provider_usage")["constrained_columns"] == ["day", "provider"]
    engine.dispose()
