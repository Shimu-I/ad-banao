#!/usr/bin/env python3
"""Mutation score of the domain (P1-19; LINT-ALL-023): run mutmut on backend/app/domain and gate at 80% killed.

    python scripts/mutation_score.py              # make mutation: mutmut run, then the gate
    python scripts/mutation_score.py --no-run     # only the gate, on the last run's results in backend/mutants/

mutmut's settings are in backend/setup.cfg ([mutmut]); it runs from backend/. The score is
(killed + timeout) / (total - skipped): a mutant no test reaches counts as surviving, and a timeout counts as
caught (the mutant made the tests hang). Writes
reports/mutation/summary.json and reports/mutation/survivors.txt (`mutmut results`; inspect one with
`mutmut show <name>`). Exit 1 when the score is under the minimum or mutmut did not produce results. The weekly
workflow (.github/workflows/mutation.yml) runs the same target; a drop of more than 5 points opens a task
(docs/testing/README.md section 6).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"  # mutmut runs here (settings in backend/setup.cfg)
STATS = BACKEND / "mutants" / "mutmut-cicd-stats.json"
REPORTS = ROOT / "reports" / "mutation"
MINIMUM = 80.0


def mutmut_command() -> list[str]:
    """The mutmut command of the environment this script runs in."""
    return [sys.executable, "-m", "mutmut"]


def mutation_score(stats: dict[str, Any]) -> float | None:
    """Percent of mutants caught, or None when there were none to judge.

    Args:
        stats: mutmut's CI/CD stats (killed, survived, total, no_tests, skipped, suspicious, timeout, ...).

    Returns:
        (killed + timeout) / (total - skipped) * 100.
    """
    judged = int(stats.get("total", 0)) - int(stats.get("skipped", 0))
    if judged <= 0:
        return None
    return 100.0 * (int(stats.get("killed", 0)) + int(stats.get("timeout", 0))) / judged


def gate(stats: dict[str, Any], minimum: float = MINIMUM) -> dict[str, Any]:
    """The summary written to reports/mutation/summary.json.

    Args:
        stats: mutmut's CI/CD stats.
        minimum: The gate in percent.

    Returns:
        The stats plus score, minimum and passed.
    """
    score = mutation_score(stats)
    return {**stats, "score": score, "minimum": minimum, "passed": score is not None and score >= minimum}


def main(argv: list[str] | None = None, mutmut: list[str] | None = None) -> int:
    """Run mutmut (unless --no-run), export its stats and apply the gate.

    Args:
        argv: Command-line arguments (default: sys.argv[1:]).
        mutmut: How to run mutmut (tests pass a stand-in).

    Returns:
        The exit code.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--no-run", action="store_true", help="only read the last run's results")
    parser.add_argument("--minimum", type=float, default=MINIMUM)
    parser.add_argument("--stats", type=Path, default=STATS)
    parser.add_argument("--reports", type=Path, default=REPORTS)
    arguments = parser.parse_args(argv)
    command = mutmut or mutmut_command()
    if not arguments.no_run:
        subprocess.run([*command, "run"], cwd=BACKEND, check=False)  # survivors make it exit non-zero; the gate decides
    subprocess.run([*command, "export-cicd-stats"], cwd=BACKEND, check=False, capture_output=True)
    if not arguments.stats.is_file():
        print(f"mutation: no results at {arguments.stats} (did mutmut run?)")
        return 1
    summary = gate(json.loads(arguments.stats.read_text(encoding="utf-8")), arguments.minimum)
    arguments.reports.mkdir(parents=True, exist_ok=True)
    (arguments.reports / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    survivors = subprocess.run([*command, "results"], cwd=BACKEND, check=False, capture_output=True, text=True)
    (arguments.reports / "survivors.txt").write_text(survivors.stdout or "", encoding="utf-8")
    score = summary["score"]
    shown = "n/a" if score is None else f"{score:.1f}%"
    print(
        f"mutation: {'PASS' if summary['passed'] else 'FAIL'} | score {shown} (minimum {arguments.minimum:.0f}%) | "
        f"killed {summary.get('killed', 0)}, timeout {summary.get('timeout', 0)}, "
        f"survived {summary.get('survived', 0)}, "
        f"no tests {summary.get('no_tests', 0)}, total {summary.get('total', 0)} | reports/mutation/"
    )
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
