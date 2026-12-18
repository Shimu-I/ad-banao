"""Flaky tests (LINT-ALL-022; P1-19): verify.py reruns a failed pytest step's failed tests once; pass-on-rerun = flaky.

Each test runs a real pytest on a tiny suite in tmp_path, with the plugin `tests.support.rerun` the repo loads.
"""

import importlib.util
import os
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("verify", ROOT / "scripts" / "verify.py")
verify = importlib.util.module_from_spec(spec)
sys.modules["verify"] = verify  # dataclasses look the module up by name
spec.loader.exec_module(verify)

CASE = "LINT-ALL-022"
SUITE = """
import pathlib
import pytest

COUNTER = pathlib.Path(__file__).with_name("runs.txt")


@pytest.mark.tc("UT-NORM-004")
def test_flaky():
    runs = int(COUNTER.read_text()) if COUNTER.exists() else 0
    COUNTER.write_text(str(runs + 1))
    assert runs > 0, "fails the first time only"


@pytest.mark.tc("UT-NORM-005")
def test_broken():
    assert 1 == 2, "always fails"


def test_fine():
    assert True
"""


def _step(tmp_path: Path, suite: str) -> tuple["verify.Step", Path]:
    (tmp_path / "test_suite.py").write_text(textwrap.dedent(suite), encoding="utf-8")
    reports = tmp_path / "reports"
    junit = reports / "junit" / "suite.xml"
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "tests.support.rerun",
               "-o", "junit_family=xunit1", f"--junitxml={junit}",
               f"--failed-ids-out={reports / 'rerun' / 'suite.jsonl'}", "test_suite.py"]  # fmt: skip
    pythonpath = os.pathsep.join([str(ROOT / "backend"), os.environ.get("PYTHONPATH", "")])
    step = verify.Step("suite", command, cwd=tmp_path, env={"PYTHONPATH": pythonpath}, junit=junit, rerun=True)
    return step, reports


@pytest.mark.tc(CASE)
def test_a_test_that_passes_on_rerun_is_flaky_and_still_fails_the_step(tmp_path):
    step, reports = _step(tmp_path, SUITE)

    (result,) = verify.run_steps([step], reports, {})

    assert result.state == "failed"
    by_case = {failure.case: failure for failure in result.failures}
    assert by_case["UT-NORM-004"].reason == verify.FLAKY
    assert by_case["UT-NORM-004"].location.startswith("test_suite.py:")
    real = [failure for failure in result.failures if failure.reason != verify.FLAKY]
    assert len(real) == 1  # test_broken failed again: a real failure, with the rerun's reason
    assert "always fails" in real[0].reason
    assert verify.exit_code([result]) == 1
    rerun = verify.read_junit(reports / "rerun" / "suite-rerun.xml")[0]
    assert (rerun.passed, rerun.failed) == (1, 1)  # only the two failed tests ran again, not test_fine
    assert "rerun of the 2 failed test(s)" in (reports / "logs" / "suite.log").read_text(encoding="utf-8")


@pytest.mark.tc(CASE)
def test_flaky_shows_in_the_summary(tmp_path):
    step, reports = _step(tmp_path, SUITE)
    results = verify.run_steps([step], reports, {})

    summary = verify.render_summary("full", results, [], reports)

    assert "UT-NORM-004 | test_suite.py:" in summary
    assert "flaky" in summary


@pytest.mark.tc(CASE)
def test_a_failure_that_stays_is_not_called_flaky(tmp_path):
    step, reports = _step(tmp_path, "def test_broken():\n    assert False, 'always fails'\n")

    (result,) = verify.run_steps([step], reports, {})

    assert result.state == "failed"
    assert all(failure.reason != verify.FLAKY for failure in result.failures)


@pytest.mark.tc(CASE)
def test_more_than_the_limit_of_failures_is_not_rerun(tmp_path):
    many = "".join(f"def test_{n}():\n    assert False\n" for n in range(verify.RERUN_LIMIT + 1))
    step, reports = _step(tmp_path, many)

    (result,) = verify.run_steps([step], reports, {})

    assert result.state == "failed"
    assert len(result.failures) == verify.RERUN_LIMIT + 1
    assert not (reports / "rerun" / "suite-rerun.xml").exists()


@pytest.mark.tc(CASE)
def test_the_rerun_command_keeps_the_tests_and_drops_coverage_testmon_and_allure(tmp_path):
    command = ["python", "-m", "pytest", "--junitxml=a.xml", "--failed-ids-out=f.jsonl", "backend/tests", "--cov",
               "--cov-report=html:reports/coverage", "--testmon", "--alluredir", "reports/allure-results",
               "--clean-alluredir", "--base-url", "http://localhost:8001", "-m", "not fuzz"]  # fmt: skip

    rerun = verify.rerun_command(command, Path("f.jsonl"), Path("g.jsonl"), Path("r.xml"))

    assert rerun == ["python", "-m", "pytest", "backend/tests", "--base-url", "http://localhost:8001", "-m",
                     "not fuzz", "--junitxml=r.xml", "--failed-ids-out=g.jsonl", "--only-ids=f.jsonl"]  # fmt: skip


@pytest.mark.tc(CASE)
def test_pytest_steps_record_their_failures_for_the_rerun():
    step = next(step for step in verify.stage_steps("full", verify.Context()) if step.name == "backend tests")

    assert step.rerun
    assert any(word.startswith("--failed-ids-out=") for word in step.command)
