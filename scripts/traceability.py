"""Traceability gate: every due catalogue case has a test, every test has a case ID, every ID exists (P1-11).

The catalogue is the tables in docs/testing/*.md (columns ID and Phase; regression.md has Status instead of Phase).
A case is due when its phase is done in docs/agent/TASKS.md (every row of that phase is `done` or `skip`); a `REG`
row is due once its Status is `fixed`. `--phase P1` previews the gate as if every phase up to P1 were done.

Tests are found in these suites, each with its own way of naming the case (docs/08-testing.md, "Case IDs in tests"):

- pytest (backend/tests and tests/e2e): `@pytest.mark.tc("UT-NORM-004")`; read by collecting with this file as a plugin.
- Vitest (web/src): the test title starts with `[UT-WEB-003]`; read with `vitest list --json`, or by scanning the test
  files when Node is not installed.
- Postman (tests/postman/*.postman_collection.json): every `pm.test` name starts with `[PM-AUTH-002]`; requests named
  `Setup: ...` only prepare data and are not tests.

Legacy test files that carry no IDs yet are listed in tests/traceability-baseline.txt, each tagged with the task that
clears it (for example `# TODO(P1-25): reason`).
An entry that no longer has an untagged test fails the gate, so the list can only shrink.

Writes reports/traceability.html (case -> tests -> last JUnit result), reports/traceability.json and a `traceability:`
line in reports/summary.md. Exit code 1 when any check fails.

Usage: python scripts/traceability.py [--phase P1]
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from defusedxml import ElementTree as SafeET

if TYPE_CHECKING:
    import pytest

ROOT = Path(__file__).resolve().parents[1]
CASE_ID = re.compile(r"^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{3}$")
ROW = re.compile(r"^\|(.+)\|\s*$")
BRACKET_IDS = re.compile(r"^\s*\[([^\]]+)\]")
TASK_ROW = re.compile(r"^\|\s*(P(\d+))-\d+\s*\|\s*([a-z]+)\s*\|")
MARK = "TO" + "DO"  # split so check_todos.py does not read the messages below as untagged markers
TASK_TAG = re.compile(rf"{MARK}\(P\d+-\d+\)")
PM_TEST = re.compile(r"""pm\.test\(\s*(["'`])(.*?)(?<!\\)\1""")
VITEST_TITLE = re.compile(
    r"""(?<![.\w$])(?:it|test)(?:\.(?:skip|only|todo|concurrent|fails|each\([^)]*\)))*\(\s*(["'`])(.*?)(?<!\\)\1"""
)
PARAMETERS = re.compile(r"\[.*\]$")
EXPORT_ENV = "TRACEABILITY_EXPORT"
PYTEST_PATHS = ("backend/tests", "tests/e2e")
MAX_LISTED = 10
RESULT_RANK = {"failed": 3, "skipped": 2, "passed": 1, "not run": 0}


@dataclass
class Case:
    """One catalogue row."""

    id: str
    title: str
    phase: str
    source: str
    due: bool = False
    tests: list[str] = field(default_factory=list)
    result: str = "not run"


@dataclass
class Test:
    """One test found in a suite, with the case IDs it names (empty when untagged)."""

    suite: str
    name: str
    file: str
    line: int
    ids: list[str]
    junit_key: str = ""


# --- pytest plugin side: loaded with `-p traceability` in the collecting subprocess -------------------------------


def pytest_collection_finish(session: pytest.Session) -> None:
    """Write every collected test with its `tc` IDs to the file named by TRACEABILITY_EXPORT."""
    target = os.environ.get(EXPORT_ENV)
    if not target:
        return
    rows = []
    for item in session.items:
        path, line, _ = item.reportinfo()
        rows.append(
            {
                "nodeid": item.nodeid,
                "path": str(Path(path).resolve()),
                "line": (line or 0) + 1,
                "ids": [str(case) for marker in item.iter_markers("tc") for case in marker.args],
            }
        )
    Path(target).write_text(json.dumps(rows), encoding="utf-8")


# --- catalogue and ledger -----------------------------------------------------------------------------------------


def _cells(line: str) -> list[str] | None:
    match = ROW.match(line.strip())
    return [cell.strip() for cell in match.group(1).split("|")] if match else None


def read_catalogue(folder: Path, root: Path) -> tuple[dict[str, Case], list[str]]:
    """Parse every table with an ID column in folder/*.md.

    Returns:
        The cases by ID, and problems (duplicate IDs).
    """
    cases: dict[str, Case] = {}
    problems: list[str] = []
    for path in sorted(folder.glob("*.md")):
        header: list[str] | None = None
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            cells = _cells(line)
            if cells is None:
                header = None
                continue
            if cells[0] == "ID":
                header = cells
                continue
            if header is None or not CASE_ID.match(cells[0]):
                continue
            row = dict(zip(header, cells, strict=False))
            where = f"{_relative(path, root)}:{number}"
            if cells[0] in cases:
                problems.append(f"{cells[0]} | {where} | duplicate ID (first in {cases[cells[0]].source})")
                continue
            phase = row.get("Phase", "")
            if not phase and row.get("Status", "").lower() == "fixed":
                phase = "fixed"
            title = row.get("Title") or row.get("Bug") or row.get("Folder / request") or row.get("Tool", "")
            cases[cells[0]] = Case(cells[0], title, phase, where)
    return cases, problems


def done_phases(tasks: Path) -> set[str]:
    """Phases whose every ledger row is `done` or `skip`."""
    states: dict[str, list[str]] = {}
    for line in tasks.read_text(encoding="utf-8").splitlines():
        match = TASK_ROW.match(line)
        if match:
            states.setdefault(match.group(1), []).append(match.group(3))
    return {phase for phase, rows in states.items() if all(state in {"done", "skip"} for state in rows)}


def _phase_number(phase: str) -> int | None:
    match = re.match(r"^P(\d+)\*?$", phase)
    return int(match.group(1)) if match else None


def mark_due(cases: dict[str, Case], done: set[str], preview: str | None) -> list[str]:
    """Set Case.due; return the due phases, sorted."""
    due = set(done)
    if preview:
        limit = _phase_number(preview)
        if limit is None:
            raise SystemExit(f"--phase must look like P1, not {preview!r}")
        due |= {f"P{n}" for n in range(limit + 1)}
    for case in cases.values():
        number = _phase_number(case.phase)
        case.due = case.phase == "fixed" or (number is not None and f"P{number}" in due)
    return sorted(due, key=lambda phase: _phase_number(phase) or 0)


# --- test discovery -----------------------------------------------------------------------------------------------


def _relative(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _split_ids(text: str) -> list[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


def collect_pytest(paths: list[Path], root: Path) -> tuple[list[Test], list[str]]:
    """Collect each path in its own pytest process (the suites have separate conftest files)."""
    tests: list[Test] = []
    problems: list[str] = []
    environment = dict(os.environ)
    environment["PYTHONPATH"] = os.pathsep.join(
        filter(None, [str(Path(__file__).parent), environment.get("PYTHONPATH")])
    )
    for path in paths:
        if not path.exists():
            continue
        with tempfile.TemporaryDirectory() as scratch:
            export = Path(scratch) / "tests.json"
            environment[EXPORT_ENV] = str(export)
            command = [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"]
            command += ["-p", "traceability", str(path)]
            done = subprocess.run(
                command, cwd=root, env=environment, capture_output=True, text=True, encoding="utf-8", check=False
            )
            if done.returncode not in {0, 5} or not export.exists():
                last = (done.stdout + done.stderr).strip().splitlines()[-3:]
                problems.append(f"{_relative(path, root)} | pytest collection failed | {' / '.join(last)}")
                continue
            for row in json.loads(export.read_text(encoding="utf-8")):
                nodeid = str(row["nodeid"])
                file = _relative(Path(row["path"]), root)
                name = file + "::" + nodeid.split("::", 1)[1] if "::" in nodeid else nodeid
                tests.append(Test("pytest", name, file, int(row["line"]), list(row["ids"]), _junit_key(name)))
    return _merge_parametrized(tests), problems


def _merge_parametrized(tests: list[Test]) -> list[Test]:
    merged: dict[str, Test] = {}
    for test in tests:
        name = PARAMETERS.sub("", test.name)
        if name in merged:
            merged[name].ids = sorted(set(merged[name].ids) | set(test.ids))
        else:
            merged[name] = Test(test.suite, name, test.file, test.line, test.ids, PARAMETERS.sub("", test.junit_key))
    return list(merged.values())


def _junit_key(name: str) -> str:
    """Map `path/test_x.py::Class::test` to the `classname::name` pytest writes in JUnit XML (parameters dropped)."""
    module, _, rest = name.partition("::")
    parts = rest.split("::")
    classname = ".".join([module.removesuffix(".py").replace("/", "."), *parts[:-1]])
    return f"{classname}::{PARAMETERS.sub('', parts[-1])}"


def collect_vitest(web: Path, root: Path, mode: str) -> tuple[list[Test], list[str]]:
    """List Vitest tests with `vitest list --json`, or scan the test files (mode static, or no npx on PATH)."""
    if not (web / "src").exists():
        return [], []
    notes: list[str] = []
    npx = shutil.which("npx")
    if mode == "list" and npx:
        done = subprocess.run(
            [npx, "vitest", "list", "--json"], cwd=web, capture_output=True, text=True, encoding="utf-8", check=False
        )
        try:
            rows = json.loads(done.stdout or "[]") if done.returncode == 0 else None
        except json.JSONDecodeError:
            rows = None
        if isinstance(rows, list):
            tests = []
            for row in rows:
                title = str(row["name"]).split(" > ")[-1]
                match = BRACKET_IDS.match(title)
                file = _relative(Path(row["file"]), root)
                tests.append(
                    Test("vitest", f"{file} > {row['name']}", file, 0, _split_ids(match.group(1)) if match else [])
                )
            return tests, notes
        notes.append("vitest list failed; scanned the test files instead")
    elif mode == "list":
        notes.append("npx not found; scanned the Vitest files instead of running vitest list")
    return _scan_vitest(web, root), notes


def _scan_vitest(web: Path, root: Path) -> list[Test]:
    tests = []
    for path in sorted(web.joinpath("src").rglob("*")):
        if not re.search(r"\.(test|spec)\.[cm]?[jt]sx?$", path.name) or "node_modules" in path.parts:
            continue
        file = _relative(path, root)
        text = path.read_text(encoding="utf-8")
        # The whole file, not line by line: Prettier puts the title of a long call on the line after `it(`.
        for match in VITEST_TITLE.finditer(text):
            number = text.count("\n", 0, match.start()) + 1
            ids = BRACKET_IDS.match(match.group(2))
            tests.append(
                Test(
                    "vitest",
                    f"{file}:{number} {match.group(2)}",
                    file,
                    number,
                    _split_ids(ids.group(1)) if ids else [],
                )
            )
    return tests


def collect_postman(folder: Path, root: Path) -> list[Test]:
    """Every `pm.test` assertion in folder/*.postman_collection.json, except in `Setup: ...` requests."""
    tests: list[Test] = []
    for path in sorted(folder.glob("*.postman_collection.json")) if folder.is_dir() else [folder]:
        file = _relative(path, root)
        data = json.loads(path.read_text(encoding="utf-8"))

        def walk(items: list[dict[str, Any]], trail: str, file: str = file) -> None:
            for item in items:
                name = f"{trail}{item['name']}"
                if "item" in item:
                    walk(item["item"], name + "/")
                    continue
                if str(item["name"]).startswith("Setup:"):
                    continue
                lines = [str(line) for event in item.get("event", []) if event.get("listen") == "test"
                         for line in event.get("script", {}).get("exec", [])]  # fmt: skip
                assertions = [match.group(2) for line in lines for match in PM_TEST.finditer(line)]
                if not assertions:
                    tests.append(Test("postman", f"{file} > {name}", file, 0, []))
                for assertion in assertions:
                    ids = BRACKET_IDS.match(assertion)
                    found = _split_ids(ids.group(1)) if ids else []
                    tests.append(Test("postman", f"{file} > {name} > {assertion}", file, 0, found))

        walk(data.get("item", []), "")
    return tests


# --- results ------------------------------------------------------------------------------------------------------


def read_junit(reports: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Results from every JUnit XML under reports/: by `classname::name` and by bracketed case ID in the name."""
    by_key: dict[str, str] = {}
    by_id: dict[str, str] = {}
    for path in sorted(reports.rglob("*.xml")) if reports.exists() else []:
        try:
            tree = SafeET.parse(path)
        except SafeET.ParseError:
            continue
        for case in tree.iter("testcase"):
            if case.find("failure") is not None or case.find("error") is not None:
                result = "failed"
            elif case.find("skipped") is not None:
                result = "skipped"
            else:
                result = "passed"
            name = case.get("name", "")
            key = f"{case.get('classname', '')}::{PARAMETERS.sub('', name)}"
            by_key[key] = _worse(by_key.get(key, "not run"), result)
            ids = BRACKET_IDS.match(name)
            for found in _split_ids(ids.group(1)) if ids else []:
                by_id[found] = _worse(by_id.get(found, "not run"), result)
    return by_key, by_id


def _worse(first: str, second: str) -> str:
    return first if RESULT_RANK[first] >= RESULT_RANK[second] else second


# --- baseline -----------------------------------------------------------------------------------------------------


def read_baseline(path: Path) -> tuple[dict[str, int], list[str]]:
    """Return the exempt files (with their line in the baseline) and malformed entries."""
    entries: dict[str, int] = {}
    problems: list[str] = []
    if not path.exists():
        return entries, problems
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        file = line.split("#", 1)[0].strip()
        if not TASK_TAG.search(line):
            problems.append(
                f"{path.name}:{number} | {file} | baseline entry names no task: add `# {MARK}(<task-id>): reason`"
            )
        entries[file] = number
    return entries, problems


# --- report -------------------------------------------------------------------------------------------------------


@dataclass
class Outcome:
    """Everything the reports show."""

    cases: dict[str, Case]
    tests: list[Test]
    due_phases: list[str]
    problems: list[str]
    notes: list[str]

    @property
    def due(self) -> list[Case]:
        """Cases due now."""
        return [case for case in self.cases.values() if case.due]

    @property
    def implemented(self) -> list[Case]:
        """Due cases that have at least one test."""
        return [case for case in self.due if case.tests]


def check(arguments: argparse.Namespace) -> Outcome:
    """Run every check and link cases to tests and results."""
    root: Path = arguments.root
    cases, problems = read_catalogue(arguments.catalogue, root)
    due_phases = mark_due(cases, done_phases(arguments.tasks), arguments.phase)
    pytest_paths = arguments.pytest_path or [root / path for path in PYTEST_PATHS]
    tests, collect_problems = collect_pytest(pytest_paths, root)
    problems += collect_problems
    web_tests, notes = collect_vitest(arguments.web, root, arguments.web_mode)
    tests += web_tests + collect_postman(arguments.postman, root)

    baseline, baseline_problems = read_baseline(arguments.baseline)
    problems += baseline_problems
    untagged_files: set[str] = set()
    for test in tests:
        if not test.ids:
            untagged_files.add(test.file)
            if test.file not in baseline:
                problems.append(f"- | {test.name} | test without ID")
        for found in test.ids:
            if found in cases:
                cases[found].tests.append(test.name)
            else:
                problems.append(f"{found} | {test.name} | unknown ID (not in the catalogue)")
    problems += [
        f"- | {file} | baseline entry has no untagged test left: remove it from {arguments.baseline.name}"
        for file in sorted(set(baseline) - untagged_files)
    ]
    problems += [f"{case.id} | {case.source} | due ({case.phase}) but no test names it" for case in cases.values()
                 if case.due and not case.tests]  # fmt: skip

    by_key, by_id = read_junit(arguments.reports)
    keys = {test.name: test.junit_key for test in tests}
    for case in cases.values():
        result = by_id.get(case.id, "not run")
        for name in case.tests:
            result = _worse(result, by_key.get(keys.get(name, ""), "not run"))
        case.result = result
    return Outcome(cases, tests, due_phases, problems, notes)


def summary_line(outcome: Outcome) -> str:
    """One line for reports/summary.md."""
    due, done = len(outcome.due), len(outcome.implemented)
    percent = f"{100 * done / due:.0f}%" if due else "100% (none due)"
    untagged = sum(1 for test in outcome.tests if not test.ids)
    status = "FAIL" if outcome.problems else "PASS"
    return (
        f"traceability: {status} | {len(outcome.cases)} cases, {due} due, {done} with tests ({percent}) | "
        f"{len(outcome.tests)} tests, {untagged} untagged (baseline) | {len(outcome.problems)} problems | "
        "reports/traceability.html"
    )


def write_reports(outcome: Outcome, reports: Path) -> str:
    """Write the HTML matrix, the JSON and the summary line; return the line."""
    reports.mkdir(parents=True, exist_ok=True)
    line = summary_line(outcome)
    summary = reports / "summary.md"
    lines = summary.read_text(encoding="utf-8").splitlines() if summary.exists() else []
    kept = [existing for existing in lines if not existing.startswith("traceability:")]
    index = next((i for i, existing in enumerate(lines) if existing.startswith("traceability:")), len(kept))
    summary.write_text("\n".join([*kept[:index], line, *kept[index:]]) + "\n", encoding="utf-8")

    payload = {
        "due_phases": outcome.due_phases,
        "problems": outcome.problems,
        "notes": outcome.notes,
        "cases": [vars(case) for case in outcome.cases.values()],
        "tests": [vars(test) for test in outcome.tests],
    }
    (reports / "traceability.json").write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    (reports / "traceability.html").write_text(_html(outcome, line), encoding="utf-8")
    return line


def _html(outcome: Outcome, line: str) -> str:
    escape = html.escape
    rows = []
    for case in outcome.cases.values():
        tests = "<br>".join(escape(name) for name in case.tests) or "&mdash;"
        state = "missing" if case.due and not case.tests else case.result.replace(" ", "-")
        rows.append(
            f'<tr class="{state}"><td>{escape(case.id)}</td><td>{escape(case.title)}</td><td>{escape(case.phase)}</td>'
            f"<td>{'yes' if case.due else 'no'}</td><td>{tests}</td><td>{escape(case.result)}</td>"
            f"<td>{escape(case.source)}</td></tr>"
        )
    problems = "".join(f"<li>{escape(problem)}</li>" for problem in outcome.problems) or "<li>none</li>"
    notes = "".join(f"<li>{escape(note)}</li>" for note in outcome.notes)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>AdBanao traceability matrix</title>
<style>
body {{ font: 14px/1.4 system-ui, sans-serif; margin: 2rem; color: #1a1a1a; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ccc; padding: 4px 6px; vertical-align: top; }}
th {{ background: #f2f2f2; text-align: left; position: sticky; top: 0; }}
tr.missing td {{ background: #fde2e2; }} tr.failed td {{ background: #fff0d6; }}
tr.passed td:nth-child(6) {{ color: #17663a; }}
code {{ background: #f2f2f2; padding: 0 3px; }}
</style></head><body>
<h1>Traceability matrix</h1>
<p><code>{escape(line)}</code></p>
<p>Due phases: {escape(", ".join(outcome.due_phases) or "none")}. A case is due when its phase is done in the ledger;
regression rows once they are fixed. Result is the worst JUnit result found under reports/ for the case's tests.</p>
<h2>Problems</h2><ul>{problems}</ul>{f"<h2>Notes</h2><ul>{notes}</ul>" if notes else ""}
<h2>Cases</h2>
<table><thead><tr><th>ID</th><th>Title</th><th>Phase</th><th>Due</th><th>Tests</th><th>Last result</th>
<th>Catalogue</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>
</body></html>
"""


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Command-line options; the defaults are the repository's own paths."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--phase", help="preview: treat every phase up to this one (e.g. P1) as done")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--catalogue", type=Path, default=ROOT / "docs" / "testing")
    parser.add_argument("--tasks", type=Path, default=ROOT / "docs" / "agent" / "TASKS.md")
    parser.add_argument("--baseline", type=Path, default=ROOT / "tests" / "traceability-baseline.txt")
    parser.add_argument("--pytest-path", type=Path, action="append", help="pytest suite to collect (repeatable)")
    parser.add_argument("--web", type=Path, default=ROOT / "web")
    parser.add_argument("--web-mode", choices=["list", "static"], default="list")
    parser.add_argument("--postman", type=Path, default=ROOT / "tests" / "postman")
    parser.add_argument("--reports", type=Path, default=ROOT / "reports")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the gate; print the summary line and the first problems."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    arguments = parse_arguments(argv)
    for required in (arguments.catalogue, arguments.tasks):
        if not required.exists():
            print(f"traceability: FAIL | {required} not found")
            return 1
    outcome = check(arguments)
    print(write_reports(outcome, arguments.reports))
    for note in outcome.notes:
        print(f"note: {note}")
    for problem in outcome.problems[:MAX_LISTED]:
        print(problem)
    if len(outcome.problems) > MAX_LISTED:
        print(f"... and {len(outcome.problems) - MAX_LISTED} more in reports/traceability.html")
    return 1 if outcome.problems else 0


if __name__ == "__main__":
    sys.exit(main())
