"""The P3-09 revision (0048): the ai_usage table, up, down and up again."""

import pytest
from sqlalchemy import inspect

from alembic import command
from app.db.session import make_engine
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)


@pytest.mark.tc("IT-DB-003")
def test_the_usage_table_comes_goes_and_comes_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    for move, revision, there in (
        (command.upgrade, "0047", False),
        (command.upgrade, "0048", True),
        (command.downgrade, "0047", False),
        (command.upgrade, "head", True),
    ):
        move(config, revision)
        assert ("ai_usage" in inspect(engine).get_table_names()) is there

    assert inspect(engine).get_pk_constraint("ai_usage")["constrained_columns"] == ["user_id", "day", "kind"]
    engine.dispose()
