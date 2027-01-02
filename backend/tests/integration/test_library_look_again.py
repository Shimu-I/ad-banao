"""Pictures of the library from before the look for objects are looked at again before ads get them (P6-11).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (IT-LIB-009, IT-DB-029).
"""

import pytest
from sqlalchemy import inspect, text, update

from alembic import command
from app.db.models import File, LibraryBackground
from app.db.session import make_engine
from app.domain.backdrops import LOOK_VERSION
from app.repositories import LibraryRepository
from app.services.library_fill import RESERVE, Stopped
from tests.integration.test_library_fill import night  # noqa: F401  (a fixture)
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)

CLEAR = '{"text": false, "objects": false, "people": false, "flags": false}'
OBJECTS = '{"text": false, "objects": true, "people": false, "flags": false}'


@pytest.fixture
def older(night):  # noqa: F811
    """A library of three pictures that were only asked about writing, and no paintings left for today."""
    made = night(seen=CLEAR)
    made.fill.run()
    made.session.execute(update(LibraryBackground).values(look_version=1))
    made.session.commit()
    made.prompts.clear()
    made.open.clear()
    made.looks = 0
    return made


def _pictures(made):
    return LibraryRepository(made.session).pictures()


def test_a_new_picture_needs_no_second_look(night):  # noqa: F811
    made = night(seen=CLEAR)
    made.fill.run()

    assert {row.look_version for row in made.rows()} == {LOOK_VERSION}
    assert len(_pictures(made)) == 3


def test_an_older_picture_is_used_again_after_a_clear_look(older):
    assert _pictures(older) == []

    older.fill.run()

    assert older.looks == 3
    assert older.open == [False] * 3  # no transaction is open while an AI looks
    assert len(_pictures(older)) == 3


def test_an_older_picture_with_objects_is_taken_out(older):
    older.seen = OBJECTS

    older.fill.run()

    older.session.expire_all()
    assert _pictures(older) == []
    assert all(older.session.get(File, row.file_id).deleted_at for row in older.rows())


def test_when_nobody_can_look_the_older_pictures_wait(older):
    older.seen = "no JSON"

    assert older.fill.run().stopped == Stopped.FAILED

    assert older.looks == 2  # one picture: the router asks a second time after an answer it cannot read
    assert older.prompts == _pictures(older) == []
    assert not any(older.session.get(File, row.file_id).deleted_at for row in older.rows())


def test_the_second_look_leaves_calls_for_people(night):  # noqa: F811
    made = night(seen=CLEAR)
    made.fill.run()
    made.session.execute(update(LibraryBackground).values(look_version=1))
    made.session.commit()
    poor = night(seen=CLEAR, texts=RESERVE)

    assert poor.fill.run().stopped == Stopped.BUDGET
    assert poor.looks == 0


def test_the_column_comes_goes_and_comes_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, "0068")
    with engine.begin() as conn:
        conn.execute(
            text(
                "insert into files (kind, storage_key, mime_type, created_at) values "
                "('background_library', 'backgrounds/a.jpg', "
                "'image/jpeg', '2026-01-01')"
            )
        )
        conn.execute(
            text(
                "insert into library_backgrounds (file_id, look, dark, families, tags, fingerprint) "
                "select id, 'natural', false, '[]', '[]', '0' from files"
            )
        )
    for move, revision, there in (
        (command.upgrade, "0069", True),
        (command.downgrade, "0068", False),
        (command.upgrade, "head", True),
    ):
        move(config, revision)
        names = {column["name"] for column in inspect(engine).get_columns("library_backgrounds")}
        assert ("look_version" in names) is there
    with engine.connect() as conn:
        assert conn.execute(text("select look_version from library_backgrounds")).scalar_one() == 1
    engine.dispose()
