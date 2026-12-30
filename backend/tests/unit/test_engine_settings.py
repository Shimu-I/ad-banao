"""How the database engine is set up: bounded connecting, no bound values in error texts (P2-13)."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.db.session import CONNECT_TIMEOUT_SECONDS, make_engine


def _connect_arguments(url, monkeypatch):
    """What the engine hands to psycopg, without connecting."""
    seen = {}

    def connect(*args, **kwargs):
        seen.update(kwargs)
        raise RuntimeError("no database in this test")

    monkeypatch.setattr("psycopg.connect", connect)
    monkeypatch.setattr("psycopg.Connection.connect", connect)
    with pytest.raises(RuntimeError, match="no database in this test"):
        make_engine(url).connect()
    return seen


@pytest.mark.tc("API-HEALTH-001")
@pytest.mark.parametrize(("query", "seconds"), [("", CONNECT_TIMEOUT_SECONDS), ("?connect_timeout=3", 3)])
def test_connecting_to_a_stopped_database_gives_up_in_time(query, seconds, monkeypatch):
    seen = _connect_arguments(f"postgresql://u:p@db.invalid/adbanao{query}", monkeypatch)

    assert int(seen["connect_timeout"]) == seconds


@pytest.mark.tc("REG-028", "SEC-LOG-001")
def test_a_database_error_does_not_quote_the_values_it_was_given():
    with make_engine("sqlite://").connect() as connection, pytest.raises(OperationalError) as caught:
        connection.execute(text("SELECT * FROM missing WHERE email = :email"), {"email": "rahima@example.com"})

    assert "rahima@example.com" not in str(caught.value)
