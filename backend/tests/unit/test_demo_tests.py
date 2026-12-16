"""scripts/demo_tests.py: reads JUnit results and builds reports/index.html and reports/summary.md (P0-10)."""

import importlib.util
from pathlib import Path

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


def test_junit_counts(tmp_path):
    path = tmp_path / "r.xml"
    path.write_text(JUNIT, encoding="utf-8")
    counts = demo.junit_counts(path)
    assert (counts.passed, counts.failed, counts.skipped) == (2, 1, 1)
    assert counts.failures == ["a.bad: assert 1 == 2"]


def test_missing_junit_means_not_run(tmp_path):
    assert demo.junit_counts(tmp_path / "none.xml") is None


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


def test_summary_lists_suites_and_first_failures(tmp_path):
    (tmp_path / "junit").mkdir()
    (tmp_path / "junit" / "unit.xml").write_text(JUNIT, encoding="utf-8")
    text = demo.build_summary(tmp_path)
    assert "| Unit tests | 2 | 1 | 1 |" in text
    assert "a.bad: assert 1 == 2" in text
    assert len(text.splitlines()) < 40
