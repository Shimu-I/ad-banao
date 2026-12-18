"""Response models send every time with a UTC offset (REG-009)."""

import json
from datetime import UTC, datetime, timedelta, timezone
from typing import Any, get_args

import pytest
from pydantic import BaseModel

from app.schemas.admin import AdminUserRow, EventRead
from app.schemas.ads import AdRead, VerificationRead
from app.schemas.auth import UserRead
from app.schemas.profiles import BrandRead, ProductRead

MODELS = [UserRead, AdminUserRow, EventRead, BrandRead, ProductRead, AdRead, VerificationRead]
NAIVE = datetime(2026, 12, 16, 18, 57, 57, 218214, tzinfo=UTC).replace(tzinfo=None)  # as SQLite returns it


def _time_fields(model: type[BaseModel]) -> list[str]:
    return [
        name
        for name, field in model.model_fields.items()
        if field.annotation is datetime or datetime in get_args(field.annotation)
    ]


@pytest.mark.tc("REG-009")
@pytest.mark.parametrize("model", MODELS, ids=lambda model: model.__name__)
def test_a_naive_time_from_sqlite_is_sent_as_utc(model):
    fields = _time_fields(model)
    dumped = model.model_validate(_filler(model) | dict.fromkeys(fields, NAIVE)).model_dump(mode="json")

    assert fields
    for name in fields:
        assert dumped[name] == "2026-12-16T18:57:57.218214Z", name


@pytest.mark.tc("REG-009")
def test_an_aware_time_keeps_its_instant():
    dhaka = timezone(timedelta(hours=6))
    moment = datetime(2026, 12, 17, 0, 57, 57, tzinfo=dhaka)

    dumped = UserRead.model_validate(_filler(UserRead) | {"created_at": moment}).model_dump_json()

    assert json.loads(dumped)["created_at"] == "2026-12-16T18:57:57Z"
    assert moment.astimezone(UTC).hour == 18


def _filler(model: type[BaseModel]) -> dict[str, Any]:
    """Smallest valid values for the non-time fields, so validation runs on the times."""
    samples = {str: "x", int: 1, bool: False, float: 1.0}
    values: dict[str, Any] = {}
    for name, field in model.model_fields.items():
        if name in _time_fields(model) or not field.is_required():
            continue
        annotation = field.annotation
        options = [annotation, *get_args(annotation)]
        if type(None) in options:
            values[name] = None
        elif list in options or getattr(annotation, "__origin__", None) is list:
            values[name] = []
        elif dict in options or getattr(annotation, "__origin__", None) is dict:
            values[name] = {}
        else:
            values[name] = next((samples[kind] for kind in options if kind in samples), "x")
    return values
