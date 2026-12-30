"""The answer of the readiness check."""

from typing import Literal

from pydantic import BaseModel

PartState = Literal["ok", "down", "missing"]


class ReadinessChecks(BaseModel):
    """The state of each part the app needs; `missing` is reported but does not stop the app."""

    database: PartState
    storage: PartState
    text_shaping: PartState


class ServiceReadiness(BaseModel):
    """The app can serve requests."""

    status: Literal["ready"] = "ready"
    checks: ReadinessChecks
