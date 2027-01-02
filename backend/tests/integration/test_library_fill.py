"""The nightly job that fills the library of backgrounds with what is left of the free allowance (P5-14).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (IT-LIB-001 to 008, IT-DB-020).
"""

import logging
import os
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, func, inspect, select
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.ai.planner.library import PER_THEME, themes
from app.ai.planner.spec import BackgroundSource
from app.ai.router import AiRouter, AiTask
from app.core.config import Settings
from app.db.models import AiProviderUsage, AuditEvent, File, Job, LibraryBackground
from app.db.session import Base, make_engine, make_sessionmaker
from app.domain.ai_background import AiBackgroundError
from app.domain.catalog import FileKind
from app.domain.jobs import JobKind, JobStatus, SystemJobKind
from app.factory import job_worker
from app.jobs.queue import JobQueue
from app.jobs.worker import JobWorker
from app.repositories import LibraryRepository, ProviderCallRepository
from app.resources import build_resources
from app.services import backgrounds as background_module
from app.services.backgrounds import BackgroundService
from app.services.file_cleanup import FileCleanup
from app.services.library_fill import RESERVE, LibraryFill, Stopped, with_library_fill
from app.services.paintings import PAINTINGS
from app.services.uow import request_units
from app.storage.local import LocalStorage
from tests.integration.test_ads_api import SessionLocal, _fake_painting, _product, people  # noqa: F401  (a fixture)
from tests.integration.test_backgrounds import NO_TEXT, TEXT, _plan
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)
from tests.support.paintings import painting
from tests.support.plugin import shared_engine

EVENING = timedelta(hours=20, minutes=5)  # after FROZEN_AT, which is midnight UTC
TODAY = datetime(2026, 1, 1, tzinfo=UTC).date()
WISHED = 3 + RESERVE


class Night:
    """The job with a painter that paints what the prompt asks for and an AI that looks at it."""

    name = "looker"

    def __init__(self, session, folder, *, paintings=WISHED, texts=60, seen=NO_TEXT, **settings):
        self.session, self.seen = session, seen
        self.prompts, self.looks, self.open = [], 0, []
        self.paint_as = lambda number, prompt: painting(prompt, number)
        self.storage, self.units = LocalStorage(folder), request_units(session)
        keys = {"cloudflare_account_id": "acc", "cloudflare_api_token": "token"}
        self.settings = Settings(
            _env_file=None,
            **keys | {"ai_cloudflare_daily_paintings": paintings, "ai_cloudflare_daily_budget": texts} | settings,
        )
        self.router = AiRouter({AiTask.VISION: [self]}, {})
        self.fill = LibraryFill(self.units, self.storage, self.router, self.settings)

    def paint(self, _settings, prompt):
        self.open.append(self.session.in_transaction())
        self.prompts.append(prompt)
        made = self.paint_as(len(self.prompts), prompt)
        if isinstance(made, Exception):
            raise made
        return made

    def complete_with_image(self, _prompt, _image):
        self.open.append(self.session.in_transaction())
        self.looks += 1
        return self.seen

    def rows(self):
        return self.session.scalars(select(LibraryBackground).order_by(LibraryBackground.file_id)).all()

    def painted_today(self):
        return ProviderCallRepository(self.session).used(PAINTINGS, TODAY)


@pytest.fixture
def night(db_session, tmp_path, monkeypatch, clock):
    clock.shift(EVENING)

    def build(**choices):
        made = Night(db_session, tmp_path, **choices)
        monkeypatch.setattr("app.providers.backgrounds.generate", made.paint)
        return made

    return build


# --- IT-LIB-001: what a night leaves behind --------------------------------------------------------------------------


def test_a_night_adds_tagged_pictures_until_the_free_paintings_are_used(night):
    made = night()

    report = made.fill.run()

    assert (report.kept, report.stopped) == (3, Stopped.BUDGET)
    rows = made.rows()
    assert len({(row.look, row.occasion) for row in rows}) == 3  # three themes, not one theme three times
    for row in rows:
        file = made.session.get(File, row.file_id)
        assert (file.kind, file.workspace_id, file.created_by) == (FileKind.BACKGROUND_LIBRARY, None, None)
        assert made.storage.get(file.storage_key)
        assert row.tags
        assert row.families
    assert made.open == [False] * 6  # three paintings and three looks, never inside a transaction
    assert made.painted_today() == 3
    assert "no text" in made.prompts[0]


def test_the_emptiest_themes_come_first_and_a_full_library_costs_nothing(night):
    made = night(paintings=1000, texts=1000)

    first = made.fill.run()
    asked = len(made.prompts)
    second = made.fill.run()

    assert first.stopped == second.stopped == Stopped.FULL
    assert len(made.rows()) == first.kept == len(themes()) * PER_THEME
    assert len(made.prompts) == asked
    assert len({(row.look, row.occasion) for row in made.rows()[: len(themes())]}) == len(themes())


# --- IT-LIB-002: room for the sellers --------------------------------------------------------------------------------


def test_paintings_of_sellers_count_and_some_are_left_for_them(night):
    made = night(paintings=RESERVE + 4)
    for _ in range(3):
        ProviderCallRepository(made.session).take(PAINTINGS, TODAY, None)
    made.session.commit()

    assert made.fill.run().kept == 1
    assert made.painted_today() == 4


@pytest.mark.parametrize("texts", [0, RESERVE])
def test_nothing_is_painted_when_the_texts_used_the_budget(night, texts):
    made = night(texts=texts)

    assert made.fill.run().stopped == Stopped.BUDGET
    assert made.prompts == []


# --- IT-LIB-003: pictures that are not kept --------------------------------------------------------------------------


def test_a_picture_with_writing_is_not_kept(night):
    made = night(seen=TEXT)

    report = made.fill.run()

    assert (report.painted, report.kept) == (3, 0)
    assert made.rows() == []
    assert list(made.storage.objects("backgrounds")) == []


def test_when_nobody_can_look_the_night_ends_after_one_picture(night):
    made = night(seen="no JSON")

    report = made.fill.run()

    assert (report.painted, report.kept, report.stopped) == (1, 0, Stopped.FAILED)
    assert list(made.storage.objects("backgrounds")) == []


def test_a_picture_in_other_colours_is_dropped_before_an_ai_looks_at_it(night):
    made = night()
    made.paint_as = lambda number, _prompt: painting("Colours: grey", number)  # neither light nor dark

    assert made.fill.run().kept == 0
    assert made.looks == 0


def test_the_same_picture_again_is_dropped(night):
    made = night()
    made.fill.run()
    kept = made.rows()
    made.session.execute(delete(AiProviderUsage))
    made.session.commit()
    first = made.storage.get(made.session.get(File, kept[0].file_id).storage_key)
    made.paint_as = lambda _number, _prompt: first

    made.fill.run()

    assert len(made.rows()) == len(kept)


def test_a_theme_that_keeps_failing_is_left_for_another_night(night):
    made = night(paintings=1000, texts=1000, seen=TEXT)

    report = made.fill.run()

    assert report.stopped == Stopped.FULL
    assert len(made.prompts) == 3 * len(themes())


# --- IT-LIB-004: when it stops ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("failure", [AiBackgroundError("no answer"), b"no picture"])
def test_a_painter_that_fails_ends_the_night_without_secrets_in_the_log(night, caplog, failure):
    made = night()
    made.paint_as = lambda _number, _prompt: failure

    with caplog.at_level(logging.INFO):
        report = made.fill.run()

    assert (report.stopped, len(made.prompts)) == (Stopped.FAILED, 1)
    assert "background library" in caplog.text
    assert "token" not in caplog.text


def test_a_person_who_waits_ends_the_night(night, model_factories):
    made = night()
    person = model_factories.UserFactory.create_sync().id
    made.session.commit()

    def paint(number, prompt):
        JobQueue(made.session).enqueue(person, JobKind.AD_RENDER, {})
        made.session.commit()
        return painting(prompt, number)

    made.paint_as = paint

    assert (made.fill.run().stopped, len(made.prompts)) == (Stopped.PERSON, 1)


def test_the_next_day_is_not_touched(night, clock):
    made = night()

    def paint(number, prompt):
        clock.shift(timedelta(hours=4))  # it is past midnight UTC now, with a new budget
        return painting(prompt, number)

    made.paint_as = paint

    assert (made.fill.run().stopped, len(made.prompts)) == (Stopped.TIME, 1)


# --- IT-LIB-005: when it runs ----------------------------------------------------------------------------------------


def test_it_is_queued_once_a_day_and_only_in_the_evening(db_session, clock):
    queue = JobQueue(db_session)
    kind = SystemJobKind.LIBRARY_FILL

    assert queue.enqueue_daily(kind) is False  # midnight
    clock.shift(timedelta(hours=19, minutes=59))
    assert queue.enqueue_daily(kind) is False
    clock.shift(timedelta(hours=3))  # 22:59
    assert queue.enqueue_daily(kind) is True
    queue.succeed(queue.claim(), {})
    assert queue.enqueue_daily(kind) is False
    clock.shift(timedelta(hours=21, minutes=2))  # 20:01 of the next day, less than a day later
    assert queue.enqueue_daily(kind) is True


@pytest.mark.parametrize(
    ("choices", "queued"),
    [
        ({}, True),
        ({"ai_library_fill": False}, False),
        ({"cloudflare_api_token": ""}, False),
        ({"ai_vision_chain": ""}, False),
    ],
)
def test_it_is_off_by_a_setting_and_without_keys(tmp_path, clock, choices, queued):
    clock.shift(EVENING)
    keys = {"cloudflare_account_id": "acc", "cloudflare_api_token": "token", "upload_dir": str(tmp_path)}
    engine = shared_engine()
    Base.metadata.create_all(engine)
    worker = job_worker(build_resources(Settings(_env_file=None, **keys | choices), engine))
    sessions = make_sessionmaker(engine)

    try:
        worker.queue_daily()
        with sessions() as session:
            kinds = set(session.scalars(select(Job.kind)))
        assert kinds == {SystemJobKind.FILES_GC, SystemJobKind.VARIANTS_DISCARD} | (
            {SystemJobKind.LIBRARY_FILL} if queued else set()
        )
    finally:
        with sessions() as session:
            session.execute(delete(Job))
            session.commit()


def test_the_worker_runs_it_and_gives_other_jobs_on(night):
    made, others = night(), []

    def other(job):
        others.append(job.kind)
        return {}

    queue = JobQueue(made.session)
    queue.enqueue_daily(SystemJobKind.LIBRARY_FILL)
    queue.enqueue_daily(SystemJobKind.FILES_GC)
    made.session.commit()
    handler = with_library_fill(made.fill, other)
    worker = JobWorker(lambda: _Borrowed(made.session), handler)

    while worker.run_next():
        pass

    job = made.session.scalars(select(Job).where(Job.kind == SystemJobKind.LIBRARY_FILL)).one()
    assert (job.status, job.result["kept"], job.result["stopped"]) == (JobStatus.SUCCEEDED, 3, "budget")
    assert others == [SystemJobKind.FILES_GC]


class _Borrowed:
    """The test's session, left open by the code that uses it."""

    def __init__(self, session):
        self._session = session

    def __enter__(self):
        return self._session

    def __exit__(self, *_error):
        return None


# --- IT-LIB-006: ads use them ----------------------------------------------------------------------------------------


def _choose(made, plan):
    return BackgroundService(made.units, made.storage, AiRouter({}, {}), made.settings).choose(0, plan)


def test_ads_get_pictures_of_the_library_and_never_one_twice(night, monkeypatch):
    monkeypatch.setattr(background_module, "LIBRARY", ())
    made = night(paintings=1000, texts=1000)
    made.fill.run()
    wanted = _plan(*[BackgroundSource.LIBRARY] * 3, occasion="eid")

    found = _choose(made, wanted)

    assert [one.source for one in found] == [BackgroundSource.LIBRARY] * 3
    assert len({one.key for one in found}) == 3
    assert found == _choose(made, wanted)
    eid = {f"ai:{made.session.get(File, row.file_id).storage_key}" for row in made.rows() if row.occasion == "eid"}
    assert {one.key for one in found} <= eid


def test_a_picture_that_was_taken_out_is_not_used_and_makes_room(night, monkeypatch):
    monkeypatch.setattr(background_module, "LIBRARY", ())
    made = night(paintings=1000, texts=1000)
    made.fill.run()
    for row in made.rows():
        made.session.get(File, row.file_id).deleted_at = datetime.now(UTC)
    made.session.commit()

    found = _choose(made, _plan(*[BackgroundSource.LIBRARY] * 3, occasion="eid"))

    assert BackgroundSource.LIBRARY not in [one.source for one in found]
    assert made.fill.run().painted > 0


# --- IT-LIB-007: the clean-up ----------------------------------------------------------------------------------------


def test_the_clean_up_leaves_the_library_and_takes_what_was_taken_out(night, clock):
    made = night()
    made.fill.run()
    clock.shift(timedelta(days=30))
    for found in list(made.storage.objects("backgrounds")):  # the disk has the real time, not the test's
        os.utime(made.storage.root / found.key, (0, 0))
    cleanup = FileCleanup(made.units, made.storage)

    assert cleanup.run(delete=True).objects == 0
    out = made.session.get(File, made.rows()[0].file_id)
    key, out.deleted_at = out.storage_key, datetime.now(UTC) - timedelta(days=8)
    made.session.commit()
    cleanup.run(delete=True)

    made.session.expire_all()
    assert len(made.rows()) == 2
    assert not made.storage.exists(key)


# --- IT-LIB-008: paintings of sellers are counted --------------------------------------------------------------------


def test_a_painting_for_a_plan_is_counted_for_the_site(night, model_factories):
    made = night()
    person = model_factories.UserFactory.create_sync().id
    made.session.commit()
    generated, plain = BackgroundSource.GENERATED, BackgroundSource.PROCEDURAL
    service = BackgroundService(made.units, made.storage, made.router, made.settings, library=())
    before = made.session.scalar(select(func.count(AuditEvent.id)))  # on PostgreSQL other tests leave some

    service.choose(person, _plan(generated, plain, plain))

    assert made.painted_today() == 1
    assert made.session.scalar(select(func.count(AuditEvent.id))) == before


def test_a_background_painted_in_the_editor_is_counted_for_the_site(people, monkeypatch):  # noqa: F811
    rina, _ = people
    ad = rina.post(f"/api/v1/products/{_product(rina)['id']}/ads", json={}).json()
    monkeypatch.setattr("app.providers.backgrounds.available", lambda settings: True)
    monkeypatch.setattr("app.providers.backgrounds.generate", lambda settings, prompt: _fake_painting())

    assert rina.post(f"/api/v1/ads/{ad['id']}/ai-background", json={"mood": "nature"}).status_code == 200

    with SessionLocal() as db:
        assert [(row.provider, row.calls) for row in db.query(AiProviderUsage)] == [("cloudflare_paintings", 1)]


# --- IT-DB-020: the table --------------------------------------------------------------------------------------------


def test_a_picture_is_for_one_look_or_one_occasion(night):
    made = night()
    made.fill.run()
    row = made.rows()[0]
    row.look, row.occasion = "natural", "eid"

    with pytest.raises(IntegrityError):
        made.session.flush()
    made.session.rollback()


def test_the_repository_hands_out_what_the_matching_needs(night):
    made = night()
    made.fill.run()

    found = LibraryRepository(made.session).pictures()

    assert all(one.key.startswith("ai:backgrounds/") and one.families and one.tags for one in found)
    assert all(len(one.looks) + len(one.occasions) == 1 for one in found)


def test_the_table_comes_goes_and_comes_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    for move, revision, there in (
        (command.upgrade, "0058", False),
        (command.upgrade, "0059", True),
        (command.downgrade, "0058", False),
        (command.upgrade, "head", True),
    ):
        move(config, revision)
        assert ("library_backgrounds" in inspect(engine).get_table_names()) is there
    engine.dispose()
