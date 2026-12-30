"""Error reports to Sentry (optional): on when SENTRY_DSN is set, and without personal data by construction.

A report holds where an error happened (type, stack, our own log text before its values are filled in) and the request
id, which finds the full line in our log. Values never leave the server: exception messages can quote emails or
statements, so they are dropped, not searched for secrets.
"""

import logging
from typing import TYPE_CHECKING

import sentry_sdk
from sentry_sdk.integrations.atexit import AtexitIntegration
from sentry_sdk.integrations.logging import LoggingIntegration

from app.core.config import Settings
from app.core.request_context import request_id_var

if TYPE_CHECKING:
    from sentry_sdk.transport import Transport
    from sentry_sdk.types import Event, Hint

HIDDEN = "[not sent: see the log line with this request id]"


def _without_values(event: "Event", hint: "Hint") -> "Event | None":
    """Keep only what cannot hold personal data; None drops the report."""
    if not str(event.get("logger", "")).startswith("app."):
        return None  # libraries write values into the text itself; unhandled errors reach us through app.errors
    event["tags"] = {"request_id": request_id_var.get()}
    event["logentry"] = {"message": event.get("logentry", {}).get("message", "")}
    event.pop("extra", None)
    for problem in event.get("exception", {}).get("values", []):
        problem["value"] = HIDDEN
    return event


def start_error_reporting(settings: Settings, transport: "Transport | None" = None) -> None:
    """Send every ERROR line of the app to Sentry from now on; does nothing without a DSN.

    Args:
        settings: `app.sentry_dsn` says where to, `app.env` is the environment shown there.
        transport: How reports are sent; tests pass their own.
    """
    if not settings.app.sentry_dsn:
        return
    sentry_sdk.init(
        dsn=settings.app.sentry_dsn,
        environment=settings.app.env,
        transport=transport,
        # Only the two we need: the others read requests, statements and outgoing calls.
        default_integrations=False,
        auto_enabling_integrations=False,
        integrations=[
            LoggingIntegration(level=None, event_level=logging.ERROR, breadcrumb_level=None),
            AtexitIntegration(callback=lambda pending, timeout: None),  # send what is waiting, print nothing
        ],
        data_collection={"stack_frame_variables": False, "user_info": False, "http_bodies": []},
        before_send=_without_values,
        max_breadcrumbs=0,
        auto_session_tracking=False,
        send_client_reports=False,
    )
