"""scripts/demo_tests.py: reads JUnit results and builds reports/index.html and reports/summary.md (P0-10)."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("demo_tests", ROOT / "scripts" / "demo_tests.py")
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)

JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" tests="4" failures="1" errors="0" skipped="1" time="2.5">
<testcase classname="a" name="ok"/>
<testcase classname="a" name="bad"><failure message="assert 1 == 2">trace</failure></testcase>
<testcase classname="a" name="skip"><skipped/></testcase>
<testcase classname="a" name="ok2"/>
</testsuite></testsuites>"""


@pytest.mark.tc("LINT-ALL-025")
def test_junit_counts(tmp_path):
    path = tmp_path / "r.xml"
    path.write_text(JUNIT, encoding="utf-8")
    counts = demo.junit_counts(path)
    assert (counts.passed, counts.failed, counts.skipped) == (2, 1, 1)
    assert counts.failures == ["a.bad: assert 1 == 2"]


@pytest.mark.tc("LINT-ALL-025")
def test_missing_junit_means_not_run(tmp_path):
    assert demo.junit_counts(tmp_path / "none.xml") is None


@pytest.mark.tc("LINT-ALL-025")
def test_index_links_every_report_with_commit_and_date(tmp_path):
    (tmp_path / "junit").mkdir()
    (tmp_path / "junit" / "unit.xml").write_text(JUNIT, encoding="utf-8")
    shots = tmp_path / "e2e" / "E2E-AD-003"
    shots.mkdir(parents=True)
    (shots / "01-create-page.png").write_bytes(b"png")
    html = demo.build_index(tmp_path, commit="abc1234", dirty=True, when="2026-12-16 18:00")
    assert "abc1234" in html
    assert "uncommitted changes" in html
    assert "2026-12-16 18:00" in html
    for link in ("pytest/unit.html", "pytest/api.html", "coverage/index.html", "newman/index.html", "e2e/report.html"):
        assert f'href="{link}"' in html
    assert 'src="e2e/E2E-AD-003/01-create-page.png"' in html
    assert "2 passed" in html
    assert "1 failed" in html
    assert "<script" not in html  # a static page that opens offline


@pytest.mark.tc("LINT-ALL-025")
def test_summary_lists_suites_and_first_failures(tmp_path):
    (tmp_path / "junit").mkdir()
    (tmp_path / "junit" / "unit.xml").write_text(JUNIT, encoding="utf-8")
    text = demo.build_summary(tmp_path)
    assert "| Unit tests | 2 | 1 | 1 |" in text
    assert "a.bad: assert 1 == 2" in text
    assert len(text.splitlines()) < 40


@pytest.mark.tc("LINT-ALL-025")
def test_index_without_a_sonar_scan_says_how_to_run_one(tmp_path):
    html = demo.build_index(tmp_path, commit="abc1234", dirty=False, when="2026-12-17 10:00")
    assert "<h2>SonarQube</h2>" in html
    assert "make sonar" in html


@pytest.mark.tc("LINT-ALL-025")
def test_index_shows_the_last_sonar_scan(tmp_path):
    (tmp_path / "sonar").mkdir()
    summary = {
        "dashboard": "http://localhost:9000/dashboard?id=adbanao",
        "analysis_date": "2026-12-17T10:00:00+0600",
        "gate": "ERROR",
        "conditions": [
            {"metric": "new_coverage", "status": "ERROR", "actual": "70.0", "threshold": "80", "comparator": "LT"}
        ],
        "measures": {"bugs": "0", "coverage": "90.1", "reliability_rating": "1.0", "security_rating": "3.0"},
    }
    (tmp_path / "sonar" / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    html = demo.build_index(tmp_path, commit="abc1234", dirty=False, when="2026-12-17 10:00")
    assert "FAILED" in html
    assert "90.1%" in html
    assert "<td>Reliability rating</td><td>A</td>" in html
    assert "<td>Security rating</td><td>C</td>" in html
    assert "<td>Maintainability rating</td><td>-</td>" in html
    assert "new_coverage" in html
    assert 'href="http://localhost:9000/dashboard?id=adbanao"' in html
    assert "<script" not in html
