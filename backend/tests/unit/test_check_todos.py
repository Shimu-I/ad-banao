"""Marker hygiene: every `TODO`/`FIXME` names a task (LINT-ALL-007 in docs/testing/lint-static.md; P1-08)."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "check_todos.py"
MARK = "TO" + "DO"  # split so this file holds no marker of its own
FIX = "FIX" + "ME"
TASKS = "| ID | Status |\n|---|---|\n| P1-08 | todo |\n| P2-11 | todo |\n"


def _run(*args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=False
    )


def _check(tmp_path, source, tasks=TASKS):
    (tmp_path / "TASKS.md").write_text(tasks, encoding="utf-8")
    sample = tmp_path / "sample.py"
    sample.write_text(source, encoding="utf-8")
    return _run("--tasks", str(tmp_path / "TASKS.md"), str(sample))


@pytest.mark.tc("LINT-ALL-007")
@pytest.mark.parametrize(
    "source",
    [
        f"x = 1  # {MARK}(P1-08): tagged\n",
        f"x = 1  # {MARK}(P1-08, P2-11): two tasks\n",
        f"// {FIX}(P2-11): tagged in another language\n",
        "x = 'no markers at all'\n",
    ],
)
def test_tagged_markers_with_known_tasks_pass(tmp_path, source):
    result = _check(tmp_path, source)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.tc("LINT-ALL-007")
@pytest.mark.parametrize(
    "source",
    [
        f"x = 1  # {MARK}: no task\n",
        f"x = 1  # {MARK} no task\n",
        f"x = 1  # {FIX}: no task\n",
        f"<!-- {MARK} -->\n",
        f"x = 1  # {MARK}(later): not a task id\n",
        f"x = 1  # {MARK}(P9-99): a task that is not in the ledger\n",
    ],
)
def test_untagged_markers_or_unknown_tasks_fail_with_file_and_line(tmp_path, source):
    result = _check(tmp_path, "ok = True\n" + source)
    assert result.returncode == 1
    assert "sample.py:2" in result.stdout


@pytest.mark.tc("LINT-ALL-007")
def test_the_repository_has_no_untagged_markers():
    result = _run()
    assert result.returncode == 0, result.stdout[-4000:] + result.stderr
