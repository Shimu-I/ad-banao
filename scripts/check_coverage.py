"""Coverage gates for the backend (P1-05): branch coverage of app/ at least 85%, app/domain at least 95%.

Run the tests with coverage first; this script reads the data file they leave and checks both gates, so the
thresholds live in one place for ``make coverage`` and CI.

Usage:
    python -m pytest --cov
    python scripts/check_coverage.py
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import coverage

ROOT = Path(__file__).resolve().parents[1]
TOTAL_MINIMUM = 85.0
DOMAIN_MINIMUM = 95.0
DOMAIN = "backend/app/domain/*"
# Still counted in the total. Its untested part is the Cloudflare HTTP call, which P2-11 moves to a provider adapter.
DOMAIN_OMIT = ["backend/app/domain/ai_background.py"]  # TODO(P2-11): remove when the network call leaves domain


def check(name: str, percent: float, minimum: float) -> bool:
    """Print one gate's result and return whether it passed.

    Args:
        name: What was measured, as shown to the reader.
        percent: The measured branch coverage.
        minimum: The lowest coverage that passes.

    Returns:
        True when ``percent`` is at least ``minimum``.
    """
    passed = percent >= minimum
    print(f"{'PASS' if passed else 'FAIL'}  {name}: {percent:.1f}% (minimum {minimum:.0f}%)")
    return passed


def main() -> int:
    """Check both gates against the coverage data of the last test run.

    Returns:
        0 when both gates pass, 1 otherwise.
    """
    data = coverage.Coverage(config_file=str(ROOT / "pyproject.toml"))
    data.load()
    total = data.report(file=io.StringIO())
    domain = data.report(file=io.StringIO(), include=[str(ROOT / DOMAIN)], omit=[str(ROOT / p) for p in DOMAIN_OMIT])
    results = [check("backend total", total, TOTAL_MINIMUM), check("app/domain", domain, DOMAIN_MINIMUM)]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
