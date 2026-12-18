"""Repo-wide pytest hooks for test-case IDs (docs/testing/README.md section 3; P1-11).

Lives at the repo root so the backend suite (backend/tests) and the Selenium suite (tests/e2e) share it.

- Every `@pytest.mark.tc(...)` must name at least one ID shaped like `UT-NORM-004` or `REG-001`; anything else stops the
  run, because a typo would otherwise hide a test from the traceability matrix.
- `--tc ID` (repeatable, or comma-separated) runs only the tests linked to those IDs: `pytest --tc UT-NORM-004`.
- The IDs of each test are recorded as a `tc` property in JUnit XML (`--junitxml`).
"""

from __future__ import annotations

import re

import pytest

CASE_ID = re.compile(r"^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{3}$")


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register `--tc`."""
    parser.addoption(
        "--tc",
        action="append",
        default=[],
        metavar="ID",
        help="run only tests linked to this case ID (repeat it or separate IDs with commas), e.g. --tc UT-NORM-004",
    )


def case_ids(item: pytest.Item) -> list[str]:
    """Return the case IDs on a test's `tc` markers (function, class and module level)."""
    return [str(case) for marker in item.iter_markers("tc") for case in marker.args]


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Reject malformed `tc` markers, then keep only the tests that `--tc` asks for."""
    problems: list[str] = []
    for item in items:
        for marker in item.iter_markers("tc"):
            if not marker.args:
                problems.append(f"{item.nodeid}: tc() names no case ID")
            problems.extend(
                f"{item.nodeid}: {case!r} is not a case ID like UT-NORM-004"
                for case in marker.args
                if not isinstance(case, str) or not CASE_ID.match(case)
            )
    if problems:
        raise pytest.UsageError("malformed tc markers:\n  " + "\n  ".join(problems))
    for item in items:
        ids = case_ids(item)
        if ids:
            # Written into JUnit XML as a <property>, so scripts/verify.py can name the case of a failure.
            item.user_properties.append(("tc", ",".join(ids)))

    wanted = {case.strip() for value in config.getoption("tc") for case in value.split(",") if case.strip()}
    if not wanted:
        return
    selected: list[pytest.Item] = []
    deselected: list[pytest.Item] = []
    for item in items:
        (selected if wanted.intersection(case_ids(item)) else deselected).append(item)
    if deselected:
        config.hook.pytest_deselected(items=deselected)
    items[:] = selected
