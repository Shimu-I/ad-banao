"""Error reports to Sentry: off without a DSN, and never with personal data (P2-13)."""

import logging

import pytest
import sentry_sdk
from sentry_sdk.transport import Transport

from app.core.config import Settings
from app.core.error_reporting import start_error_reporting
from app.core.request_context import request_id_var

DSN = "https://public@sentry.invalid/1"


class _Outbox(Transport):
    """Keeps the envelopes instead of sending them."""

    def __init__(self):
        super().__init__()
        self.envelopes = []

    def capture_envelope(self, envelope):
        self.envelopes.append(envelope)

    @property
    def events(self):
        return [event for envelope in self.envelopes if (event := envelope.get_event())]


@pytest.fixture
def outbox():
    box = _Outbox()
    start_error_reporting(Settings(_env_file=None, app_env="test", sentry_dsn=DSN), transport=box)
    yield box
    sentry_sdk.get_global_scope().set_client(None)


@pytest.mark.tc("SEC-LOG-001")
def test_without_a_dsn_nothing_is_started():
    start_error_reporting(Settings(_env_file=None, app_env="test", sentry_dsn=""))

    assert not sentry_sdk.get_client().is_active()


def _fail_with(private):
    raise ValueError(f"Key (email)=({private})")


@pytest.mark.tc("SEC-LOG-001")
def test_a_logged_error_is_reported_with_its_request_id_and_code_but_no_values(outbox):
    token = request_id_var.set("req-abc-123")
    try:
        _fail_with("rahima@example.com hunter2")
    except ValueError:
        logging.getLogger("app.errors").exception(
            "unhandled error on %s", "/people/rahima@example.com", extra={"who": "rahima@example.com"}
        )
    finally:
        request_id_var.reset(token)

    [event] = outbox.events
    assert event["tags"]["request_id"] == "req-abc-123"
    assert event["environment"] == "test"
    assert event["logentry"]["message"] == "unhandled error on %s"
    [problem] = event["exception"]["values"]
    assert problem["type"] == "ValueError"
    assert problem["stacktrace"]["frames"][-1]["function"] == "_fail_with"
    sent = str({**event, "exception": {**problem, "stacktrace": None}})
    assert "rahima" not in sent
    assert "hunter2" not in sent
    assert all("vars" not in frame for frame in problem["stacktrace"]["frames"])


@pytest.mark.tc("SEC-LOG-001")
def test_other_lines_send_nothing(outbox):
    logging.getLogger("app.access").info("GET /health -> 200")
    logging.getLogger("app.jobs").warning("still busy")
    logging.getLogger("uvicorn.error").error("Traceback ... postgresql://owner:hunter2@db")
    sentry_sdk.flush()

    assert outbox.envelopes == []


@pytest.mark.tc("SEC-LOG-001")
def test_the_app_starts_reporting_with_its_own_settings(monkeypatch):
    from app import factory

    started = []
    monkeypatch.setattr(factory, "start_error_reporting", started.append)
    settings = Settings(_env_file=None, app_env="test", sentry_dsn=DSN)

    factory.create_app(settings)

    assert started == [settings]
