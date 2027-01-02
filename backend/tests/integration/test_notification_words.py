"""Revision 0068: notifications can hold the code and values of their sentences (P6-09)."""

from sqlalchemy import inspect, text

from alembic import command
from app.db.session import make_engine
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)

COLUMNS = {"title_words", "body_words"}


def _columns(engine):
    return {column["name"] for column in inspect(engine).get_columns("notifications")}


def test_the_columns_come_empty_and_go_without_the_texts(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, "0067")
    with engine.begin() as conn:
        conn.execute(
            text(
                "insert into users (email, display_name, language, created_at, updated_at) "
                "values ('rina@example.com', 'Rina', 'en', '2026-01-01', '2026-01-01')"
            )
        )
        conn.execute(
            text(
                "insert into notifications (user_id, title, body, kind, created_at) "
                "values (1, 'Hello', 'Text', 'message', '2026-01-01')"
            )
        )
    command.upgrade(config, "0068")
    with engine.connect() as conn:
        row = conn.execute(text("select title, title_words, body_words from notifications")).one()
    assert tuple(row) == ("Hello", None, None)

    command.downgrade(config, "0067")

    with engine.connect() as conn:
        assert conn.execute(text("select title, body from notifications")).one() == ("Hello", "Text")
    assert not COLUMNS & _columns(engine)
    command.upgrade(config, "head")
    assert _columns(engine) >= COLUMNS
    engine.dispose()
