"""Flaky-test detection (P1-19): record which tests failed, and run only those again.

Loaded for every pytest run (`-p tests.support.rerun` in pytest.ini). scripts/verify.py uses it: each pytest step writes
its failures with `--failed-ids-out`; when the step failed, the runner runs the same command once more with
`--only-ids` on that file. A test that fails and then passes is flaky: it is reported as such and still fails the
build (docs/testing/README.md: zero flakes in mandatory suites; fix it or quarantine it with a REG row).

Each line of the file is JSON: {"nodeid": ..., "location": "file:line", "ids": [case ids from the tc marker]}.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    """The two options scripts/verify.py passes."""
    group = parser.getgroup("rerun", "flaky-test detection (scripts/verify.py)")
    group.addoption("--failed-ids-out", default=None, help="write the failed tests here, one JSON line each")
    group.addoption("--only-ids", default=None, help="run only the tests listed in this file (from --failed-ids-out)")


def read_ids(path: Path) -> list[dict[str, object]]:
    """The entries of a --failed-ids-out file (empty when it is missing).

    Args:
        path: The file.

    Returns:
        One dict per failed test.
    """
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def pytest_configure(config: pytest.Config) -> None:
    """Register the recorder for this session."""
    config.pluginmanager.register(Recorder(config), "adbanao-rerun-recorder")


class Recorder:
    """Keeps each test's case IDs and the tests that failed.

    Attributes:
        config: The session's config.
        cases: Case IDs (from the tc marker) by node id.
        failed: The failed tests by node id, as written to --failed-ids-out.
    """

    def __init__(self, config: pytest.Config) -> None:
        """Start empty."""
        self.config = config
        self.cases: dict[str, list[str]] = {}
        self.failed: dict[str, dict[str, object]] = {}

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(self, items: list[pytest.Item]) -> None:
        """Remember each test's case IDs; with --only-ids, keep only the listed tests."""
        self.cases = {item.nodeid: [str(c) for m in item.iter_markers("tc") for c in m.args] for item in items}
        only = self.config.getoption("only_ids")
        if not only:
            return
        wanted = {str(entry["nodeid"]) for entry in read_ids(Path(only))}
        dropped = [item for item in items if item.nodeid not in wanted]
        if dropped:
            self.config.hook.pytest_deselected(items=dropped)
        items[:] = [item for item in items if item.nodeid in wanted]

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """Note every test that failed in setup, call or teardown (a strict xfail that passes counts too)."""
        if report.failed:
            file, line, _ = report.location
            self.failed.setdefault(
                report.nodeid,
                {
                    "nodeid": report.nodeid,
                    "location": f"{file}:{(line or 0) + 1}",
                    "ids": self.cases.get(report.nodeid, []),
                },
            )

    def pytest_sessionfinish(self) -> None:
        """Write the failed tests for scripts/verify.py."""
        target = self.config.getoption("failed_ids_out")
        if target:
            path = Path(target)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(json.dumps(entry) + "\n" for entry in self.failed.values()), encoding="utf-8")
