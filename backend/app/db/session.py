"""Engine and session-factory builders, the declarative base and the request session dependency.

Nothing here connects at import time: `app.factory.build_resources` makes the engine for one app and keeps it on
`app.state`, and `get_db` opens sessions from that app's factory.
"""

from collections.abc import Iterator
from typing import Any

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.url import is_in_memory_sqlite, is_sqlite, normalize_database_url


class Base(DeclarativeBase):
    """Base class of every table model."""

    pass


def make_engine(url: str) -> Engine:
    """Create the engine for a database URL, with the settings each database needs."""
    url = normalize_database_url(url)
    if is_sqlite(url):
        kwargs: dict[str, Any] = {"connect_args": {"check_same_thread": False}}
        if is_in_memory_sqlite(url):
            # One shared connection, otherwise each new connection sees an empty database.
            kwargs["poolclass"] = StaticPool
        return create_engine(url, **kwargs)
    # pool_pre_ping recovers from connections that free-tier hosts close while idle.
    return create_engine(url, pool_pre_ping=True)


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
