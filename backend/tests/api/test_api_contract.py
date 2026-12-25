"""The API contract file and the operation names in it (LINT-API-014)."""

import json
import re
from pathlib import Path

import pytest

from app.cli import openapi_document

SNAPSHOT = Path(__file__).resolve().parents[3] / "tests" / "contract" / "openapi.json"
# FastAPI's own names hold the path and end in the method, so they change whenever the path does.
GENERATED = re.compile(r".*[^a-z_].*|.*_(get|post|put|patch|delete)")


def _operations(document):
    return {
        f"{method.upper()} {path}": operation
        for path, item in document["paths"].items()
        for method, operation in item.items()
    }


@pytest.mark.tc("LINT-API-014")
def test_the_openapi_document_matches_the_reviewed_snapshot():
    current, reviewed = openapi_document(), json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    now = _operations(current) | current["components"]["schemas"]
    before = _operations(reviewed) | reviewed["components"]["schemas"]

    changed = [name for name in sorted(now.keys() | before.keys()) if now.get(name) != before.get(name)]

    assert not changed, f"the API contract changed: {changed}. If that is on purpose, run `make openapi` and commit it"
    assert current == reviewed, "the API contract changed: run `make openapi` if that is on purpose"


@pytest.mark.tc("LINT-API-014")
def test_every_operation_has_its_own_chosen_name():
    names = [operation["operationId"] for operation in _operations(openapi_document()).values()]

    assert len(names) == len(set(names))
    assert [name for name in names if GENERATED.fullmatch(name)] == []


@pytest.mark.tc("LINT-API-014")
def test_the_contract_leaves_out_the_test_only_routes():
    assert all(path.startswith(("/api/v1/", "/health")) for path in openapi_document()["paths"])
