"""Traceability gate: catalogue cases, test IDs and `--tc` (LINT-ALL-018 in docs/testing/lint-static.md; P1-11)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "traceability.py"
CASE = "LINT-ALL-018"

CATALOGUE = """# UT
| ID | Title | Phase | Steps | Expected | Pri |
|---|---|---|---|---|---|
| UT-DEMO-001 | Due case | P1 | call it | works | P1 |
| UT-DEMO-002 | Later case | P2 | call it | works | P1 |
| UT-WEB-001 | Web case | P2 | render | shows | P1 |
| PM-DEMO-001 | Postman case | P2 | request | 200 | P1 |
"""
REGRESSION = """# REG
| ID | Date | Bug | Test (suite) | Expected after fix | Status |
|---|---|---|---|---|---|
| REG-901 | 2026-12-16 | old bug | unit | fixed | fixed |
| REG-902 | 2026-12-16 | open bug | unit | fixed | open |
"""
TASKS_P1_DONE = "| ID | St | Deps |\n|---|---|---|\n| P1-01 | done | - |\n| P1-02 | done | - |\n| P2-01 | todo | - |\n"
TASKS_P1_OPEN = "| ID | St | Deps |\n|---|---|---|\n| P1-01 | done | - |\n| P1-02 | wip | - |\n"
TAGGED = """import pytest

@pytest.mark.tc("UT-DEMO-001")
def test_due():
    pass

@pytest.mark.tc("REG-901", "UT-DEMO-002")
@pytest.mark.parametrize("n", [1, 2])
def test_regression(n):
    pass
"""
UNTAGGED = "def test_without_id():\n    pass\n"
UNKNOWN = 'import pytest\n\n@pytest.mark.tc("UT-NOPE-999")\ndef test_unknown():\n    pass\n'


def _project(tmp_path, tests=None, tasks=TASKS_P1_DONE, baseline=""):
    """Lay out a catalogue, a ledger, a pytest tree and an empty web/Postman area under tmp_path."""
    (tmp_path / "catalogue").mkdir(parents=True)
    (tmp_path / "catalogue" / "unit.md").write_text(CATALOGUE, encoding="utf-8")
    (tmp_path / "catalogue" / "regression.md").write_text(REGRESSION, encoding="utf-8")
    (tmp_path / "TASKS.md").write_text(tasks, encoding="utf-8")
    (tmp_path / "baseline.txt").write_text(baseline, encoding="utf-8")
    suite = tmp_path / "suite"
    suite.mkdir()
    (suite / "pytest.ini").write_text("[pytest]\nmarkers =\n    tc(*ids): case ids\n", encoding="utf-8")
    for name, body in (tests if tests is not None else {"test_tagged.py": TAGGED}).items():
        (suite / name).write_text(body, encoding="utf-8")
    (tmp_path / "web" / "src").mkdir(parents=True)
    (tmp_path / "postman").mkdir()
    return tmp_path


def _run(project, *extra):
    reports = project / "reports"
    args = [
        sys.executable, str(SCRIPT),
        "--root", str(project),
        "--catalogue", str(project / "catalogue"),
        "--tasks", str(project / "TASKS.md"),
        "--baseline", str(project / "baseline.txt"),
        "--pytest-path", str(project / "suite"),
        "--web", str(project / "web"), "--web-mode", "static",
        "--postman", str(project / "postman"),
        "--reports", str(reports),
        *extra,
    ]  # fmt: skip
    return subprocess.run(args, cwd=project, capture_output=True, text=True, encoding="utf-8", check=False)


@pytest.mark.tc(CASE)
def test_green_project_passes_and_writes_matrix_and_summary_line(tmp_path):
    project = _project(tmp_path)
    (project / "reports").mkdir()
    (project / "reports" / "summary.md").write_text("# Summary\nunit: 3 passed\ntraceability: old line\n", "utf-8")

    result = _run(project)

    assert result.returncode == 0, result.stdout + result.stderr
    page = (project / "reports" / "traceability.html").read_text(encoding="utf-8")
    assert "UT-DEMO-001" in page
    assert "suite/test_tagged.py::test_due" in page
    summary = (project / "reports" / "summary.md").read_text(encoding="utf-8").splitlines()
    assert summary[:2] == ["# Summary", "unit: 3 passed"]
    assert [line for line in summary if line.startswith("traceability:")] == [summary[2]]
    assert "PASS" in summary[2]
    data = json.loads((project / "reports" / "traceability.json").read_text(encoding="utf-8"))
    assert data["due_phases"] == ["P1"]
    assert {case["id"] for case in data["cases"] if case["due"]} == {"UT-DEMO-001", "REG-901"}


@pytest.mark.tc(CASE)
def test_due_case_without_test_fails_naming_the_case(tmp_path):
    project = _project(tmp_path, tests={"test_other.py": TAGGED.replace('"UT-DEMO-001"', '"UT-DEMO-002"')})

    result = _run(project)

    assert result.returncode == 1
    assert "UT-DEMO-001" in result.stdout
    assert "no test" in result.stdout
    assert "FAIL" in (project / "reports" / "summary.md").read_text(encoding="utf-8")


@pytest.mark.tc(CASE)
def test_fixed_regression_row_is_due_and_open_one_is_not(tmp_path):
    project = _project(tmp_path, tests={"test_tagged.py": TAGGED.replace('"REG-901", ', "")})

    result = _run(project)

    assert result.returncode == 1
    assert "REG-901" in result.stdout
    assert "REG-902" not in result.stdout


@pytest.mark.tc(CASE)
def test_test_without_id_fails_naming_the_test(tmp_path):
    project = _project(tmp_path, tests={"test_tagged.py": TAGGED, "test_plain.py": UNTAGGED})

    result = _run(project)

    assert result.returncode == 1
    assert "suite/test_plain.py::test_without_id" in result.stdout
    assert "test without ID" in result.stdout


@pytest.mark.tc(CASE)
def test_unknown_id_fails_naming_the_id(tmp_path):
    project = _project(tmp_path, tests={"test_tagged.py": TAGGED, "test_unknown.py": UNKNOWN})

    result = _run(project)

    assert result.returncode == 1
    assert "UT-NOPE-999" in result.stdout
    assert "unknown ID" in result.stdout


@pytest.mark.tc(CASE)
def test_baseline_exempts_listed_files_and_stale_entries_fail(tmp_path):
    files = {"test_tagged.py": TAGGED, "test_plain.py": UNTAGGED}
    listed = _project(tmp_path / "a", tests=files, baseline="suite/test_plain.py  # TODO(P1-25): tag it\n")
    assert _run(listed).returncode == 0

    stale = _project(tmp_path / "b", baseline="suite/test_tagged.py  # TODO(P1-25): tag it\n")
    result = _run(stale)
    assert result.returncode == 1
    assert "suite/test_tagged.py" in result.stdout
    assert "baseline" in result.stdout


@pytest.mark.tc(CASE)
def test_baseline_entry_needs_a_task_id(tmp_path):
    project = _project(tmp_path, tests={"test_plain.py": UNTAGGED}, baseline="suite/test_plain.py\n")

    result = _run(project)

    assert result.returncode == 1
    assert "baseline entry names no task" in result.stdout


@pytest.mark.tc(CASE)
def test_cases_are_due_only_when_their_phase_is_done_or_named(tmp_path):
    later = 'import pytest\n\n@pytest.mark.tc("UT-DEMO-002", "REG-901")\ndef test_x():\n    pass\n'
    project = _project(tmp_path, tests={"test_plain.py": later}, tasks=TASKS_P1_OPEN)

    assert _run(project).returncode == 0
    previewed = _run(project, "--phase", "P1")
    assert previewed.returncode == 1
    assert "UT-DEMO-001" in previewed.stdout


@pytest.mark.tc(CASE)
def test_postman_assertions_need_a_bracketed_id_except_setup_requests(tmp_path):
    def request(name, *tests):
        lines = [f'pm.test("{test}", () => pm.response.to.have.status(200));' for test in tests]
        return {"name": name, "event": [{"listen": "test", "script": {"exec": lines}}], "request": {}}

    collection = {
        "info": {"name": "Demo"},
        "item": [{"name": "Folder", "item": [
            request("Setup: sign up", "status 201"),
            request("PM-DEMO-001 Get", "[PM-DEMO-001] status 200", "[PM-DEMO-001] schema"),
            request("Untagged", "status 200"),
        ]}],
    }  # fmt: skip
    project = _project(tmp_path)
    (project / "postman" / "Demo.postman_collection.json").write_text(json.dumps(collection), encoding="utf-8")

    result = _run(project)

    assert result.returncode == 1
    assert "Folder/Untagged" in result.stdout
    assert "Setup" not in result.stdout
    assert "PM-DEMO-001" in (project / "reports" / "traceability.html").read_text(encoding="utf-8")


@pytest.mark.tc(CASE)
def test_vitest_titles_need_a_bracketed_id(tmp_path):
    project = _project(tmp_path)
    web_test = project / "web" / "src" / "locales.test.ts"
    web_test.write_text(
        'describe("locales", () => {\n'
        '  it("[UT-WEB-001] same keys", () => {});\n'
        '  it("no empty text", () => {});\n'
        "});\n",
        encoding="utf-8",
    )

    result = _run(project)

    assert result.returncode == 1
    assert "web/src/locales.test.ts:3" in result.stdout
    assert "web/src/locales.test.ts:2" not in result.stdout


@pytest.mark.tc(CASE)
def test_a_vitest_title_on_the_line_after_the_call_is_read(tmp_path):
    """Prettier puts the title of a long `it(` call on its own line; the static scan must still see its ID."""
    project = _project(tmp_path)
    web_test = project / "web" / "src" / "locales.test.ts"
    web_test.write_text(
        'describe("locales", () => {\n'
        "  it(\n"
        '    "[UT-WEB-001] same keys",\n'
        "    () => {},\n"
        "    1000,\n"
        "  );\n"
        "  it(\n"
        '    "no empty text",\n'
        "    () => {},\n"
        "  );\n"
        "});\n",
        encoding="utf-8",
    )

    result = _run(project)

    assert result.returncode == 1
    assert "web/src/locales.test.ts:7" in result.stdout  # the untagged one, at the line of its call
    assert "web/src/locales.test.ts:2" not in result.stdout


@pytest.mark.tc(CASE)
def test_junit_results_show_in_the_matrix(tmp_path):
    project = _project(tmp_path)
    junit = project / "reports" / "junit"
    junit.mkdir(parents=True)
    (junit / "unit.xml").write_text(
        '<testsuites><testsuite name="pytest">'
        '<testcase classname="suite.test_tagged" name="test_due"><failure message="boom"/></testcase>'
        "</testsuite></testsuites>",
        encoding="utf-8",
    )

    _run(project)

    data = json.loads((project / "reports" / "traceability.json").read_text(encoding="utf-8"))
    due = next(case for case in data["cases"] if case["id"] == "UT-DEMO-001")
    assert due["result"] == "failed"


@pytest.mark.tc(CASE)
def test_tc_option_selects_tests_by_case_id():
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "--tc", "LINT-ALL-007",
         "backend/tests/unit/test_check_todos.py", "backend/tests/unit/test_generation.py"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False,
    )  # fmt: skip

    assert result.returncode == 0, result.stdout + result.stderr
    collected = [line for line in result.stdout.splitlines() if "::" in line]
    assert collected
    assert all("test_check_todos.py" in line for line in collected)


@pytest.mark.tc(CASE)
def test_malformed_tc_marker_is_a_usage_error(tmp_path):
    (tmp_path / "pytest.ini").write_text("[pytest]\nmarkers =\n    tc(*ids): case ids\n", encoding="utf-8")
    (tmp_path / "conftest.py").write_text((ROOT / "conftest.py").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "test_bad.py").write_text(
        'import pytest\n\n@pytest.mark.tc("not an id")\ndef test_a():\n    pass\n\n'
        "@pytest.mark.tc()\ndef test_b():\n    pass\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", str(tmp_path)],
        cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", check=False,
    )  # fmt: skip

    assert result.returncode != 0
    assert "not an id" in result.stdout + result.stderr
    assert "test_b" in result.stdout + result.stderr
