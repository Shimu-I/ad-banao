"""The clean-up of stored pictures (P3-06): what it deletes, what it must leave, and when it runs."""

import logging
import os
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, inspect, select, text

from alembic import command
from app import cli
from app.core.config import Settings
from app.db.models import File, Job, ProductImage, StoredFile
from app.db.session import Base, make_engine, make_sessionmaker
from app.domain.catalog import FileKind
from app.domain.images import inspect_image
from app.domain.jobs import JobStatus, SystemJobKind
from app.jobs.queue import JobQueue
from app.jobs.worker import JobWorker
from app.repositories import FileRepository
from app.services.file_cleanup import FileCleanup, with_file_cleanup
from app.services.files import StorageService
from app.services.uow import request_units
from app.storage import DatabaseStorage, LocalStorage
from tests.integration.test_files import png
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)
from tests.support.plugin import shared_engine

OLD, NEW = timedelta(days=1, minutes=1), timedelta(hours=23)


@pytest.fixture
def storage(tmp_path):
    return LocalStorage(tmp_path)


@pytest.fixture
def cleanup(db_session, storage):
    return FileCleanup(request_units(db_session), storage)


def _store(storage, key, age):
    storage.put(key, b"picture", "image/jpeg")
    moment = (datetime.now(UTC) - age).timestamp()
    os.utime(storage.root / key, (moment, moment))
    return key


def _name(letter, folder="products"):
    return f"{folder}/{letter * 64}.jpg"


def _marked(session, file, age):
    file.deleted_at = datetime.now(UTC) - age
    session.commit()
    return file


@pytest.mark.tc("IT-STOR-002")
def test_only_old_objects_that_nothing_names_are_deleted(cleanup, storage, model_factories):
    product = model_factories.ProductFactory.create_sync(image_sha256="a" * 64)
    referenced = _store(storage, product.image_path, OLD)
    unreferenced_old = _store(storage, _name("b"), OLD)
    unreferenced_new = _store(storage, _name("c"), NEW)

    report = cleanup.run(delete=True)

    assert storage.exists(referenced)
    assert not storage.exists(unreferenced_old)
    assert storage.exists(unreferenced_new)
    assert (report.objects_seen, report.objects, report.bytes, report.deleted) == (3, 1, len(b"picture"), True)


@pytest.mark.tc("IT-STOR-002")
def test_a_dry_run_reports_the_same_and_deletes_nothing(cleanup, storage, db_session, model_factories, caplog):
    product = model_factories.ProductFactory.create_sync()
    file = model_factories.FileFactory.create_sync(workspace_id=product.workspace_id)
    _marked(db_session, file, timedelta(days=8))
    keys = [_store(storage, file.storage_key, OLD), _store(storage, _name("b"), OLD)]

    with caplog.at_level(logging.INFO, logger="app.services.file_cleanup"):
        planned = cleanup.run(delete=False)

    assert all(storage.exists(key) for key in keys)
    assert db_session.scalar(select(File.id)) == file.id
    assert (planned.rows, planned.objects, planned.deleted) == (1, 2, False)
    assert "rows=1 objects=2" in caplog.text
    done = cleanup.run(delete=True)
    assert (done.rows, done.objects) == (planned.rows, planned.objects)
    assert not any(storage.exists(key) for key in keys)


@pytest.mark.tc("IT-STOR-002")
@pytest.mark.parametrize("days", [6, 8])
def test_a_deleted_file_goes_after_seven_days(cleanup, storage, db_session, model_factories, days):
    product = model_factories.ProductFactory.create_sync()
    file = model_factories.FileFactory.create_sync(workspace_id=product.workspace_id)
    key = _store(storage, _marked(db_session, file, timedelta(days=days)).storage_key, OLD)

    cleanup.run(delete=True)

    assert storage.exists(key) is (days < 7)
    assert (db_session.scalar(select(File.id)) is not None) is (days < 7)


@pytest.mark.tc("IT-STOR-002")
@pytest.mark.parametrize("use", ["photo", "logo", "avatar"])
def test_a_marked_file_that_is_still_used_stays(cleanup, storage, db_session, model_factories, use):
    product = model_factories.ProductFactory.create_sync(image_sha256="a" * 64)
    file = product.photo
    if use != "photo":
        db_session.execute(delete(ProductImage))
        if use == "logo":
            product.brand.logo_file = file
        else:
            model_factories.owner_of(product.brand).avatar_file = file
    key = _store(storage, _marked(db_session, file, timedelta(days=30)).storage_key, OLD)

    assert cleanup.run(delete=True).rows == 0
    assert storage.exists(key)


@pytest.mark.tc("IT-STOR-002")
def test_bytes_shared_with_another_workspace_stay(cleanup, storage, db_session, model_factories):
    mine, theirs = (model_factories.ProductFactory.create_sync(image_sha256="a" * 64) for _ in range(2))
    file = mine.photo
    db_session.execute(delete(ProductImage).where(ProductImage.product_id == mine.id))
    key = _store(storage, _marked(db_session, file, timedelta(days=8)).storage_key, OLD)

    assert cleanup.run(delete=True).rows == 1
    assert storage.exists(key)
    assert db_session.scalars(select(File.workspace_id)).all() == [theirs.workspace_id]


@pytest.mark.tc("IT-STOR-002")
def test_pictures_that_only_an_ad_names_stay(cleanup, storage, db_session, model_factories):
    drawn, photo, painted = _name("a", "ads"), _name("b"), _name("c", "backgrounds")
    scene = {"photo_key": photo, "background": f"ai:{painted}"}
    ad = model_factories.AdFactory.create_sync(rendered_image_path=drawn, scene=scene)
    marked = model_factories.FileFactory.create_sync(workspace_id=ad.workspace_id, sha256="b" * 64)
    _marked(db_session, marked, timedelta(days=8))
    for key in (drawn, photo, painted):
        _store(storage, key, OLD)

    report = cleanup.run(delete=True)

    assert (report.rows, report.objects) == (0, 0)
    assert all(storage.exists(key) for key in (drawn, photo, painted))


@pytest.mark.tc("IT-STOR-002")
def test_pictures_that_a_product_brand_or_person_shows_stay(cleanup, storage, db_session, model_factories):
    product = model_factories.ProductFactory.create_sync()
    home, person, named = product.workspace_id, model_factories.owner_of(product.brand), {}
    for letter, thing, link in (
        ("a", product, "photo"),
        ("b", product.brand, "logo_file"),
        ("c", person, "avatar_file"),
    ):
        named[link] = _store(storage, _name(letter), OLD)
        place = None if thing is person else home
        file = model_factories.FileFactory.create_sync(workspace_id=place, storage_key=named[link])
        setattr(thing, link, file)
    db_session.commit()

    assert cleanup.run(delete=True).objects == 0
    assert all(storage.exists(key) for key in named.values())


@pytest.mark.tc("IT-STOR-002")
def test_folders_that_are_not_the_apps_are_left_alone(cleanup, storage):
    backup = _store(storage, _name("a", "dumps"), timedelta(days=400))

    assert cleanup.run(delete=True).objects_seen == 0
    assert storage.exists(backup)


@pytest.mark.tc("IT-STOR-002")
def test_an_upload_of_old_bytes_saves_them_from_the_cleanup(cleanup, storage):
    data = png()
    files = StorageService(storage)
    key = files.save(data, inspect_image(data), FileKind.PRODUCT_PHOTO).storage_key
    drawn = files.save_render(data, 800, 600).storage_key
    for stored in (key, drawn):
        _store(storage, stored, timedelta(days=30))

    files.save(data, inspect_image(data), FileKind.PRODUCT_PHOTO)  # its row is not saved yet when the clean-up runs
    files.save_render(data, 800, 600)

    assert cleanup.run(delete=True).objects == 0
    assert (storage.get(key), storage.get(drawn)) == (data, data)


@pytest.mark.tc("IT-STOR-002")
def test_an_upload_during_the_cleanup_wins(cleanup, storage, monkeypatch):
    key = _store(storage, _name("a"), OLD)
    delete_older = storage.delete_older

    def uploaded_just_before(name, before):
        storage.put(name, b"again", "image/jpeg")
        return delete_older(name, before)

    monkeypatch.setattr(storage, "delete_older", uploaded_just_before)

    assert cleanup.run(delete=True).objects == 0
    assert storage.get(key) == b"again"


@pytest.mark.tc("IT-STOR-002")
def test_a_marked_file_that_is_uploaded_again_is_in_use(db_session, model_factories):
    product = model_factories.ProductFactory.create_sync()
    for whose in (product.workspace_id, None):
        file = model_factories.FileFactory.create_sync(
            workspace_id=whose, created_by=model_factories.owner_of(product.brand).id
        )
        _marked(db_session, file, timedelta(days=30))
        values = {"kind": file.kind, "storage_key": file.storage_key, "mime_type": file.mime_type}

        again = FileRepository(db_session).put(whose, model_factories.owner_of(product.brand).id, values)

        assert (again.id, again.deleted_at) == (file.id, None)


@pytest.mark.tc("IT-STOR-002")
def test_the_storage_is_never_called_inside_a_transaction(storage, tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'own.db'}")
    Base.metadata.create_all(engine)
    sessions = make_sessionmaker(engine)
    opened = []

    class Watched(LocalStorage):
        def objects(self, folder):
            for found in super().objects(folder):
                opened.append(session.in_transaction())
                yield found

        def delete_older(self, key, before):
            opened.append(session.in_transaction())
            return super().delete_older(key, before)

    for letter in "ab":
        _store(storage, _name(letter), OLD)
    with sessions() as session:
        report = FileCleanup(request_units(session), Watched(tmp_path)).run(delete=True)
    engine.dispose()

    assert report.objects == 2
    assert opened == [False] * 4


@pytest.mark.tc("IT-STOR-002")
def test_the_job_is_queued_once_a_day(db_session, clock):
    queue = JobQueue(db_session)

    assert queue.enqueue_daily(SystemJobKind.FILES_GC) is True
    assert queue.enqueue_daily(SystemJobKind.FILES_GC) is False
    clock.shift(timedelta(days=2))
    assert queue.enqueue_daily(SystemJobKind.FILES_GC) is False  # the first one has not run yet
    queue.succeed(queue.claim(), {})
    assert queue.enqueue_daily(SystemJobKind.FILES_GC) is True
    queue.succeed(queue.claim(), {})
    clock.shift(timedelta(hours=23))
    assert queue.enqueue_daily(SystemJobKind.FILES_GC) is False
    clock.shift(timedelta(days=8))
    assert queue.enqueue_daily(SystemJobKind.FILES_GC) is True
    assert len(db_session.scalars(select(Job.id)).all()) == 1  # the finished ones are forgotten


@pytest.mark.tc("IT-STOR-002")
def test_the_database_refuses_a_second_waiting_job(db_session):
    first = {"user_id": None, "kind": SystemJobKind.FILES_GC, "payload": {}}
    db_session.add(Job(**first))
    db_session.commit()
    db_session.add(Job(**first))

    with pytest.raises(Exception, match=r"(?i)unique"):
        db_session.commit()
    db_session.rollback()


@pytest.mark.tc("IT-STOR-002")
@pytest.mark.parametrize("switched_on", [False, True])
def test_the_worker_queues_and_runs_the_cleanup(storage, switched_on):
    """With real commits, as the worker thread does; the setting decides whether anything is deleted."""
    engine = shared_engine()
    Base.metadata.create_all(engine)
    sessions = make_sessionmaker(engine)
    key = _store(storage, _name("a"), OLD)
    asked = []

    def others(job):
        asked.append(job.kind)
        return {}

    try:
        with sessions() as session:
            cleanup = FileCleanup(request_units(session), storage)
            handler = with_file_cleanup(cleanup, others, delete=switched_on)
            worker = JobWorker(sessions, handler, daily=[SystemJobKind.FILES_GC])
            worker.queue_daily()
            worker.queue_daily()
            assert worker.run_next() is True
            assert worker.run_next() is False
        with sessions() as session:
            job = session.scalars(select(Job)).one()
            assert (job.user_id, job.status) == (None, JobStatus.SUCCEEDED)
            assert (job.result["objects"], job.result["deleted"]) == (1, switched_on)
        assert storage.exists(key) is not switched_on
        assert asked == []
    finally:
        with sessions() as session:
            session.execute(delete(Job))
            session.commit()


@pytest.mark.tc("IT-STOR-002")
def test_deleting_must_be_switched_on():
    assert Settings(_env_file=None).storage.gc_delete is False


@pytest.mark.tc("IT-STOR-002")
def test_the_command_only_reports_unless_told_to_delete(tmp_path, monkeypatch, capsys):
    settings = Settings(
        _env_file=None, database_url=f"sqlite:///{tmp_path / 'cli.db'}", upload_dir=str(tmp_path / "up")
    )
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    engine = make_engine(settings.database.url)
    Base.metadata.create_all(engine)
    engine.dispose()
    storage = LocalStorage(tmp_path / "up")
    key = _store(storage, _name("a"), OLD)

    assert cli.main(["clean-files"]) == 0
    assert "Would delete 0 rows and 1 of 1 stored pictures" in capsys.readouterr().out
    assert storage.exists(key)
    assert cli.main(["clean-files", "--delete"]) == 0
    assert "Deleted 0 rows and 1 of 1 stored pictures" in capsys.readouterr().out
    assert not storage.exists(key)


@pytest.mark.tc("IT-STOR-002")
def test_the_database_storage_does_not_load_the_bytes_to_list_them(db_session):
    db_session.add(StoredFile(key=_name("a"), content_type="image/jpeg", data=b"1234", size_bytes=4))
    db_session.commit()
    storage = DatabaseStorage(lambda: _Borrowed(db_session))

    (found,) = storage.objects("products")

    assert (found.key, found.size_bytes, found.stored_at.tzinfo) == (_name("a"), 4, UTC)


class _Borrowed:
    """The test's session, left open by the code that uses it."""

    def __init__(self, session):
        self._session = session

    def __enter__(self):
        return self._session

    def __exit__(self, *_error):
        return None


@pytest.mark.tc("IT-STOR-002")
def test_jobs_without_a_person_go_with_the_downgrade(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, "0041")
    insert = "insert into jobs (user_id, kind, payload, run_after, created_at) values (:user, :kind, '{}', :at, :at)"
    with engine.begin() as conn:
        conn.execute(
            text("insert into users (email, display_name, language) values ('a@example.com', 'A', 'en')"),
        )
        person = conn.scalar(text("select id from users"))
        for user, kind in ((person, "ad.render"), (None, "files.gc")):
            conn.execute(text(insert), {"user": user, "kind": kind, "at": "2026-01-01 00:00:00"})

    command.downgrade(config, "0040")

    with engine.connect() as conn:
        assert conn.execute(text("select user_id, kind from jobs")).all() == [(person, "ad.render")]
    column = next(c for c in inspect(engine).get_columns("jobs") if c["name"] == "user_id")
    assert column["nullable"] is False
    command.upgrade(config, "head")
    engine.dispose()
