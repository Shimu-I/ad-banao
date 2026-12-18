"""scripts/mutation_score.py: the mutation gate on app/domain (LINT-ALL-023; P1-19)."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("mutation_score", ROOT / "scripts" / "mutation_score.py")
mutation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mutation)

CASE = "LINT-ALL-023"
FAKE_MUTMUT = [sys.executable, "-c", "import sys; print('fake mutmut', *sys.argv[1:])"]


def _stats(tmp_path: Path, **counts: int) -> Path:
    path = tmp_path / "mutmut-cicd-stats.json"
    base = {"killed": 0, "survived": 0, "total": 0, "no_tests": 0, "skipped": 0, "suspicious": 0, "timeout": 0}
    path.write_text(json.dumps({**base, **counts}), encoding="utf-8")
    return path


@pytest.mark.tc(CASE)
def test_score_counts_timeouts_as_caught_and_ignores_skipped():
    stats = {"killed": 70, "timeout": 10, "survived": 15, "no_tests": 5, "skipped": 20, "total": 120}

    assert mutation.mutation_score(stats) == pytest.approx(80.0)  # (70 + 10) / (120 - 20)
    assert mutation.mutation_score({"total": 3, "skipped": 3}) is None


@pytest.mark.tc(CASE)
@pytest.mark.parametrize(("killed", "code"), [(80, 0), (79, 1)])
def test_the_gate_is_80_percent(tmp_path, killed, code, capsys):
    stats = _stats(tmp_path, killed=killed, survived=100 - killed, total=100)
    reports = tmp_path / "reports"

    assert mutation.main(["--no-run", "--stats", str(stats), "--reports", str(reports)], FAKE_MUTMUT) == code

    summary = json.loads((reports / "summary.json").read_text(encoding="utf-8"))
    assert summary["score"] == pytest.approx(killed)
    assert summary["passed"] is (code == 0)
    assert (reports / "survivors.txt").read_text(encoding="utf-8").startswith("fake mutmut results")
    assert ("PASS" if code == 0 else "FAIL") in capsys.readouterr().out


@pytest.mark.tc(CASE)
def test_no_results_fails(tmp_path):
    reports = tmp_path / "reports"

    assert (
        mutation.main(["--no-run", "--stats", str(tmp_path / "none.json"), "--reports", str(reports)], FAKE_MUTMUT) == 1
    )
    assert mutation.main(["--no-run", "--stats", str(_stats(tmp_path)), "--reports", str(reports)], FAKE_MUTMUT) == 1


@pytest.mark.tc(CASE)
def test_mutmut_is_configured_for_the_domain_only():
    import configparser

    config = configparser.ConfigParser()
    config.read(ROOT / "backend" / "setup.cfg", encoding="utf-8")

    assert config.get("mutmut", "only_mutate") == "app/domain/*"
    assert config.get("mutmut", "pytest_add_cli_args_test_selection") == "tests/unit"
    assert (ROOT / "backend" / "mutmut-pytest.ini").is_file()
