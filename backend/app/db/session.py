"""Engine and session-factory builders, the declarative base and the request session dependency.

Nothing here connects at import time: `app.factory.build_resources` makes the engine for one app and keeps it on
`app.state`, and `get_db` opens sessions from that app's factory.
"""

from collections.abc import Iterator
from typing import Any

from fastapi import Request
from sqlalchemy import MetaData, create_engine, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import ConnectionPoolEntry, StaticPool

from app.db.ad_state import add_ad_state, remove_ad_state
from app.db.catalogue_values import add_currencies
from app.db.conventions import NAMING_CONVENTION, add_citext, add_updated_at_triggers
from app.db.url import is_in_memory_sqlite, is_sqlite, normalize_database_url
from app.db.workspace_triggers import add_workspace_triggers

CONNECT_TIMEOUT_SECONDS = 10
"""How long to wait for the database to accept a connection, unless DATABASE_URL says (`?connect_timeout=5`)."""


class Base(DeclarativeBase):
    """Base class of every table model."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


event.listen(Base.metadata, "before_create", add_citext)
event.listen(Base.metadata, "after_create", add_updated_at_triggers)
event.listen(Base.metadata, "after_create", add_workspace_triggers)
event.listen(Base.metadata, "after_create", add_currencies)
event.listen(Base.metadata, "after_create", add_ad_state)
event.listen(Base.metadata, "before_drop", remove_ad_state)


def _enforce_foreign_keys(connection: DBAPIConnection, record: ConnectionPoolEntry) -> None:
    """SQLite ignores foreign keys by default.

    A deleted account would then leave its password behind, and SQLite gives its id to the next account.
    """
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def make_engine(url: str) -> Engine:
    """Create the engine for a database URL, with the settings each database needs.

    Errors never quote the values of a statement (hide_parameters): they end up in logs, and values can be emails or
    password hashes.
    """
    url = normalize_database_url(url)
    if is_sqlite(url):
        kwargs: dict[str, Any] = {"connect_args": {"check_same_thread": False}}
        if is_in_memory_sqlite(url):
            # One shared connection, otherwise each new connection sees an empty database.
            kwargs["poolclass"] = StaticPool
        engine = create_engine(url, hide_parameters=True, **kwargs)
        event.listen(engine, "connect", _enforce_foreign_keys)
        return engine
    # Values in connect_args would win over the URL's, so a limit written in DATABASE_URL is left alone.
    limits = {} if "connect_timeout" in make_url(url).query else {"connect_timeout": CONNECT_TIMEOUT_SECONDS}
    # pool_pre_ping recovers from connections that free-tier hosts close while idle.
    return create_engine(url, pool_pre_ping=True, hide_parameters=True, connect_args=limits)


def make_sessionmaker(engine: Engine) -> sessionmaker[Session]:
    """Return the session factory the app uses for an engine."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db(request: Request) -> Iterator[Session]:
    """Give a request its own session from the app's session factory and close it afterwards."""
    db: Session = request.app.state.resources.sessionmaker()
    try:
        yield db
    finally:
        db.close()
