"""A backup restored into an empty PostgreSQL database is the same database (P7-04)."""

import re
import shutil
import subprocess
from contextlib import contextmanager
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, inspect, make_url, text

from alembic import command
from app.db.models import StoredFile, User
from app.db.session import make_engine, make_sessionmaker
from app.storage import LocalStorage
from tests.integration.test_migrations import _PG, _config
from tests.unit.test_backup_db import script

NOW = datetime(2027, 1, 1, 20, 30, tzinfo=UTC)
PICTURE = bytes(range(256)) * 40

pytestmark = [pytest.mark.tc("IT-STOR-001"), pytest.mark.enable_socket]


def _major(said):
    """The major version in the answer of `pg_dump --version`."""
    return int(re.search(r"\(PostgreSQL\) (\d+)", said)[1])


def _tool_is_new_enough(server):
    if shutil.which("pg_dump") is None:
        return False
    said = subprocess.run(["pg_dump", "--version"], capture_output=True, text=True, check=True).stdout
    return _major(said) >= server


@pytest.mark.parametrize(
    ("said", "major"),
    [("pg_dump (PostgreSQL) 18.7\n", 18), ("pg_dump (PostgreSQL) 19.0 (Ubuntu 19.0-2.pgdg26.04+1)\n", 19)],
)
def test_the_version_is_read_from_every_package(said, major):
    assert _major(said) == major


@pytest.fixture
def new_database():
    """Makes throwaway databases on the test server."""
    if not _PG.startswith("postgres"):
        pytest.skip("set TEST_DATABASE_URL to a PostgreSQL URL")
    from app.db.url import normalize_database_url

    address = make_url(normalize_database_url(_PG))
    admin = create_engine(address, isolation_level="AUTOCOMMIT")
    with admin.connect() as db:
        db.execute(text("select 1"))
        if not _tool_is_new_enough(db.dialect.server_version_info[0]):
            admin.dispose()
            pytest.skip("pg_dump is missing or older than the server")
    made = []

    def make(name):
        made.append(f"baktest_{name}")
        with admin.connect() as db:
            db.execute(text(f"drop database if exists {made[-1]} with (force)"))
            db.execute(text(f"create database {made[-1]}"))
        return address.set(drivername="postgresql", database=made[-1]).render_as_string(hide_password=False)

    yield make
    with admin.connect() as db:
        for name in made:
            db.execute(text(f"drop database if exists {name} with (force)"))
    admin.dispose()


@contextmanager
def _session(url):
    engine = make_engine(url)
    with make_sessionmaker(engine)() as db:
        yield db
    engine.dispose()


@pytest.fixture
def source(new_database):
    """A migrated database with a person and a picture in it."""
    url = new_database("source")
    command.upgrade(_config(url.replace("postgresql://", "postgresql+psycopg://", 1)), "head")
    with _session(url) as db:
        db.add(User(email="Asha@example.com", password_hash="x", display_name="আশা"))
        db.add(StoredFile(key="products/a.jpg", content_type="image/jpeg", data=PICTURE, size_bytes=len(PICTURE)))
        db.commit()
    return url


@pytest.fixture
def storage(tmp_path):
    return LocalStorage(tmp_path)


@pytest.mark.tc("IT-BKP-001")
def test_everything_comes_back(source, new_database, storage):
    target = new_database("target")

    made = script.backup(source, storage, NOW)
    script.restore(target, storage, NOW)

    assert (made.rows["users"], made.rows["stored_files"], made.rows["alembic_version"]) == (1, 1, 1)
    with _session(source) as before, _session(target) as after:
        assert after.query(User).one().display_name == "আশা"
        assert after.query(StoredFile).one().data == PICTURE
        assert after.query(User).filter(User.email == "asha@EXAMPLE.com").count() == 1  # citext came along
        parts = [
            (sorted(look.get_view_names()), {table: look.get_indexes(table) for table in look.get_table_names()})
            for look in (inspect(before.get_bind()), inspect(after.get_bind()))
        ]
        assert parts[0] == parts[1]
        after.add(User(email="next@example.com", password_hash="x", display_name="Next"))
        after.commit()  # the id counters continue after the restored rows


@pytest.mark.tc("IT-BKP-001")
def test_a_database_with_something_in_it_is_not_touched(source, storage):
    script.backup(source, storage, NOW)

    with pytest.raises(script.BackupError, match="not empty"):
        script.restore(source, storage, NOW)

    with _session(source) as db:
        assert db.query(User).count() == 1


@pytest.mark.tc("IT-BKP-001")
def test_a_damaged_backup_is_not_restored(source, new_database, storage):
    target = new_database("target")
    script.backup(source, storage, NOW)
    storage.put(script._key(NOW, "dump"), b"half a dump")

    with pytest.raises(script.BackupError, match="not the one that was made"):
        script.restore(target, storage, NOW)


def test_an_empty_database_is_no_backup(new_database, storage):
    with pytest.raises(script.BackupError, match="no tables"):
        script.backup(new_database("target"), storage, NOW)

    assert script.backups(storage) == []


def test_a_wrong_address_is_reported_without_the_password(source, storage):
    wrong = make_url(source).set(username="nobody", password="s3cret-word").render_as_string(hide_password=False)

    with pytest.raises(script.BackupError) as failed:
        script.backup(wrong, storage, NOW)

    assert "s3cret-word" not in str(failed.value)
    assert "nobody" not in str(failed.value)


def test_the_commands_work_with_a_folder_instead_of_a_bucket(source, new_database, tmp_path, capsys):
    folder = {"BACKUP_DIR": str(tmp_path / "backups")}

    assert script.main(["backup"], {"DATABASE_URL": source, **folder}) == 0
    assert script.main(["list"], folder) == 0
    name = capsys.readouterr().out.splitlines()[-1]
    assert script.main(["restore", name], {"RESTORE_DATABASE_URL": new_database("target"), **folder}) == 0
    assert "Every table has the rows it had" in capsys.readouterr().out
    assert script.main(["restore", "yesterday"], {"RESTORE_DATABASE_URL": source, **folder}) == 1
    assert "not a name from the list" in capsys.readouterr().err
