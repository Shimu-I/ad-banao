"""Fixtures every backend test can use (P1-13). backend/tests/conftest.py imports them all.

Always on (autouse):
    seeded_random     random and the factories start from SEED in every test (UT-INFRA-008).
    no_outside_network sockets may connect only to this machine; mark a test `enable_socket` to lift it.

On request:
    db_session         a Session inside a transaction that is rolled back after the test (IT-INFRA-002).
    model_factories    tests.support.factories, saving through db_session (`UserFactory.create_sync()`).
    app_client         TestClient of a new app whose requests use db_session.

Helpers (P2-01): `shared_engine()` is the one engine of a test run; `make_app()` builds an app on it;
`use_ai_providers(app, monkeypatch, [...])` gives an app other AI providers for one test.
    clock              time frozen at 2026-01-01T00:00Z; `clock.shift(timedelta(...))`, `clock.move_to(...)`.
    scripted_ai        `scripted_ai(reply, ProviderError(...), ...)` -> ScriptedProvider.
    fake_dns           FakeResolver with no names.
    mail_sink          MAIL_SINK=file into a temporary folder; `.messages(to)`.
    fake_idp           the fake identity provider served on 127.0.0.1; `.url`, `.client_id`, `.client_secret`.
"""

from __future__ import annotations

import random
import socket
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest
import pytest_socket
import time_machine
from fastapi import FastAPI
from sqlalchemy import event
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session

from tests.support import factories
from tests.support.fakes import FakeResolver, ScriptedProvider

SEED = factories.SEED
FROZEN_AT = datetime(2026, 1, 1, tzinfo=UTC)
LOCAL_HOSTS = ["127.0.0.1", "::1", "localhost"]


_ENGINE: list[Engine] = []


def shared_engine() -> Engine:
    """The engine every app and session of this test run uses (one in-memory SQLite database is one connection)."""
    if not _ENGINE:
        from app.core.config import get_settings
        from app.db.session import make_engine

        _ENGINE.append(make_engine(get_settings().database.url))
    return _ENGINE[0]


def make_app(settings: Any = None) -> FastAPI:
    """A new app on the shared engine, built from settings (default: the current environment).

    The app reads settings live through get_settings, so fixtures that change the environment after the app was built
    (mail_sink, monkeypatch.setenv + cache_clear) still apply, as they did before settings moved onto app.state.
    """
    from app.api.v1.deps import get_app_settings
    from app.api.v1.limits import get_rate_limiter
    from app.core.config import get_settings
    from app.factory import create_app
    from app.resources import build_resources

    settings = settings if settings is not None else get_settings()
    app = create_app(settings, build_resources(settings, engine=shared_engine()))
    app.dependency_overrides[get_app_settings] = get_settings
    # Every test client has the same address. The rate limit tests (test_api_rate_limits.py) remove this override.
    app.dependency_overrides[get_rate_limiter] = lambda: None
    return app


def use_ai_providers(app: FastAPI, monkeypatch: pytest.MonkeyPatch, providers: list[Any]) -> None:
    """For this test only, the app's routes try these AI providers instead of the configured ones."""
    from app.api.v1.deps import get_ai_providers

    monkeypatch.setitem(app.dependency_overrides, get_ai_providers, lambda: providers)


def pytest_report_header() -> str:
    """Say which seed the run uses."""
    return f"random seed: {SEED} (tests.support.factories.SEED)"


@pytest.fixture(autouse=True)
def seeded_random() -> None:
    random.seed(SEED)
    factories.reseed(SEED)


@pytest.fixture(autouse=True)
def no_outside_network(request: pytest.FixtureRequest) -> None:
    # pytest-socket lifts the restriction again after each test (its own teardown hook).
    if request.node.get_closest_marker("enable_socket") is None:
        pytest_socket.socket_allow_hosts(LOCAL_HOSTS, allow_unix_socket=True)


@pytest.fixture(autouse=True)
def csrf_token_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test clients act like the web app: they send the csrf_token cookie back as X-CSRF-Token (P2-12).

    A test of the CSRF check itself passes its own X-CSRF-Token header (a wrong or empty one), which is kept.
    """
    original = httpx.Client.request

    def request(self: httpx.Client, method: str, url: Any, **kwargs: Any) -> httpx.Response:
        token = self.cookies.get("csrf_token")
        headers = httpx.Headers(kwargs.pop("headers", None))
        if token and method.upper() not in {"GET", "HEAD", "OPTIONS"} and "X-CSRF-Token" not in headers:
            headers["X-CSRF-Token"] = token
        return original(self, method, url, headers=headers, **kwargs)

    monkeypatch.setattr(httpx.Client, "request", request)


def _close_undone_savepoints(connection: Connection) -> None:
    """Release a savepoint that was rolled back before the next one starts.

    ROLLBACK TO SAVEPOINT leaves the savepoint open, so the next one would sit inside it. After thousands of requests in
    one test (the fuzz run) PostgreSQL has no room left for the locks of all those levels.
    """
    undone: list[str] = []

    @event.listens_for(connection, "rollback_savepoint")
    def rolled_back(_: Connection, name: str, __: None) -> None:
        undone[:] = [name]  # the savepoints inside it are gone

    @event.listens_for(connection, "release_savepoint")
    def released(_: Connection, name: str, __: None) -> None:
        undone.clear()  # it took an undone one inside it along

    @event.listens_for(connection, "savepoint")
    def starting(conn: Connection, name: str) -> None:
        if undone:
            conn.exec_driver_sql(f"RELEASE SAVEPOINT {undone.pop()}")


@pytest.fixture
def db_session() -> Iterator[Session]:
    """A session whose work is rolled back after the test, also when the code under test commits.

    The outer transaction belongs to the connection; the session commits only savepoints inside it.
    """
    from app.db.session import Base

    engine = shared_engine()
    Base.metadata.create_all(bind=engine)
    connection = engine.connect()
    sqlite = engine.dialect.name == "sqlite"
    if sqlite:
        # pysqlite starts transactions late and on its own, so savepoints and the final rollback would not undo
        # anything. SQLAlchemy's documented fix: switch that off and emit BEGIN ourselves, for this connection only.
        raw = connection.connection.driver_connection
        previous_level = raw.isolation_level
        raw.isolation_level = None
        event.listen(connection, "begin", _emit_begin)
    _close_undone_savepoints(connection)
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        if sqlite:
            event.remove(connection, "begin", _emit_begin)
            raw.isolation_level = previous_level
        connection.close()


def _emit_begin(connection: Connection) -> None:
    connection.exec_driver_sql("BEGIN")


@pytest.fixture
def model_factories(db_session: Session) -> Iterator[ModuleType]:
    """The factories module, saving through db_session."""
    factories.bind(db_session)
    try:
        yield factories
    finally:
        factories.bind(None)


@pytest.fixture
def app_client(db_session: Session) -> Iterator[object]:
    """A TestClient whose requests read and write through db_session (so they are rolled back too)."""
    from fastapi.testclient import TestClient

    from app.db.session import get_db

    app = make_app()

    def shared_session() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = shared_session
    # No `with`: that runs the lifespan, whose create_all borrows the shared in-memory SQLite connection and,
    # returning it to the pool, rolls back the outer transaction (REG-010). db_session already made the tables.
    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()


@pytest.fixture
def clock() -> Iterator[time_machine.Traveller]:
    """Time stands still at FROZEN_AT until the test shifts it."""
    with time_machine.travel(FROZEN_AT, tick=False) as traveller:
        yield traveller


@pytest.fixture
def scripted_ai() -> Callable[..., ScriptedProvider]:
    """Make a ScriptedProvider: `scripted_ai('{"headline": "x"}', ProviderError("quota"))`."""

    def make(*replies: str | Exception) -> ScriptedProvider:
        return ScriptedProvider(replies)

    return make


@pytest.fixture
def fake_dns() -> FakeResolver:
    """A resolver that knows no names until the test adds them."""
    return FakeResolver()


@dataclass
class MailSink:
    """The mail sink folder of one test."""

    folder: Path

    def messages(self, to: str) -> list[dict[str, str]]:
        """Messages for an address, oldest first."""
        from app.core.config import get_settings
        from app.providers.mail import sink_messages

        return sink_messages(get_settings(), to)


@pytest.fixture
def mail_sink(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[MailSink]:
    """Email on, written to a temporary folder instead of sent (MAIL_SINK=file)."""
    from app.core.config import get_settings

    folder = tmp_path / "mail"
    monkeypatch.setenv("MAIL_SINK", "file")
    monkeypatch.setenv("MAIL_SINK_DIR", str(folder))
    get_settings.cache_clear()
    try:
        yield MailSink(folder)
    finally:
        get_settings.cache_clear()


@dataclass(frozen=True)
class FakeIdp:
    """Where the running fake identity provider answers."""

    url: str
    client_id: str
    client_secret: str


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


@pytest.fixture
def fake_idp() -> Iterator[FakeIdp]:
    """The fake identity provider, served over real HTTP on 127.0.0.1 for the length of the test."""
    import uvicorn

    from tests.support import fake_idp as idp

    port = _free_port()
    url = f"http://127.0.0.1:{port}"
    server = uvicorn.Server(uvicorn.Config(idp.create_app(url), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        if time.monotonic() > deadline or not thread.is_alive():
            raise RuntimeError("the fake identity provider did not start")
        time.sleep(0.02)  # waiting for a server thread we just started; it has no event to wait on
    try:
        yield FakeIdp(url, idp.DEFAULT_CLIENT_ID, idp.DEFAULT_CLIENT_SECRET)
    finally:
        server.should_exit = True
        thread.join(timeout=10)
