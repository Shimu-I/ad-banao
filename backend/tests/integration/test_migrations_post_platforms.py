"""The P5-12 revision (0058): a post text for Instagram, up, down and up again."""

import pytest
from sqlalchemy import inspect

from alembic import command
from app.db.session import make_engine
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)


@pytest.mark.tc("IT-DB-003")
def test_the_post_platforms_grow_shrink_and_grow(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    for move, revision, there in (
        (command.upgrade, "0057", False),
        (command.upgrade, "0058", True),
        (command.downgrade, "0057", False),
        (command.upgrade, "head", True),
    ):
        move(config, revision)
        checks = inspect(engine).get_check_constraints("ad_post_texts")
        assert len(checks) == 1
        assert ("'instagram'" in checks[0]["sqltext"]) is there
        assert "'igreels'" in checks[0]["sqltext"]
    engine.dispose()
