"""scripts/evidence_site.py: reports/ -> reports/site/, honest about what ran, and opens offline (P1-18).

LINT-ALL-020: the index, badges and links; a missing report is "not run", never passed.
LINT-ALL-021: no page loads a script, style or image from another host, and none carries an analytics tag.
"""

import importlib.util
import json
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("evidence_site", ROOT / "scripts" / "evidence_site.py")
site_builder = importlib.util.module_from_spec(spec)
sys.modules["evidence_site"] = site_builder  # dataclasses look the module up by name
spec.loader.exec_module(site_builder)

SITE = "LINT-ALL-020"
OFFLINE = "LINT-ALL-021"
STAMP = site_builder.Stamp("abc1234", dirty=True, when="2026-12-17 10:00")


def junit(passed: int, failed: int = 0, skipped: int = 0) -> str:
    cases = [f'<testcase classname="t" name="ok{i}"/>' for i in range(passed)]
    cases += [f'<testcase classname="t" name="bad{i}"><failure message="boom {i}"/></testcase>' for i in range(failed)]
    cases += [f'<testcase classname="t" name="skip{i}"><skipped/></testcase>' for i in range(skipped)]
    return f'<?xml version="1.0"?><testsuites><testsuite name="s" time="1">{"".join(cases)}</testsuite></testsuites>'


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def reports(tmp_path: Path) -> Path:
    """A reports folder as `make evidence` leaves it, all green."""
    root = tmp_path / "reports"
    write(root / "junit" / "backend-tests.xml", junit(40, skipped=2))
    write(root / "junit" / "web-tests.xml", junit(10))
    write(root / "junit" / "schemathesis.xml", junit(1))
    write(root / "logs" / "schemathesis.log", "55 operations, 0 failures <ok>")
    write(root / "newman" / "junit.xml", junit(20))
    write(
        root / "newman" / "index.html",
        '<html><head><link rel="stylesheet" href="https://cdn.example/bootstrap.css">'
        '<script src="https://cdn.example/jquery.js"></script></head><body><div class="collapse">PM-AUTH-002 passed'
        "</div><script>$('x').hide()</script></body></html>",
    )
    write(root / "junit" / "selenium.xml", junit(5))
    write(root / "allure-results" / "x-result.json", '{"name": "E2E-AUTH-001", "status": "passed"}')
    write(root / "e2e" / "E2E-AUTH-001" / "01-sign-up.png", "png")
    write(root / "coverage" / "index.html", "<html><body>92%</body></html>")
    write(
        root / "coverage.xml",
        '<coverage lines-valid="900" lines-covered="810" branches-valid="100" branches-covered="80"/>',
    )
    write(
        root / "web-coverage" / "clover.xml",
        '<coverage><project><metrics statements="20" coveredstatements="17"/></project></coverage>',
    )
    write(root / "web-coverage" / "index.html", "<html><body>85%</body></html>")
    write(
        root / "traceability.json",
        json.dumps({"cases": [{"id": "A-001", "due": True, "tests": ["t"]}, {"id": "A-002", "due": False}],
                    "problems": []}),
    )  # fmt: skip
    write(root / "traceability.html", "<html><body>matrix</body></html>")
    for scanner in site_builder.SCANNERS:
        write(root / "junit" / f"{scanner.step}.xml", junit(1))
    write(
        root / "security" / "semgrep.sarif",
        json.dumps({"runs": [{"results": [{"level": "warning"}, {"level": "note"}]}]}),
    )
    write(
        root / "security" / "zap-baseline.json",
        json.dumps({"site": [{"alerts": [{"riskdesc": "Medium (High)"}, {"riskdesc": "Low (Medium)"}]}]}),
    )
    write(root / "security" / "zap-baseline.html", "<html><body>zap</body></html>")
    write(root / "security" / "pip-audit.json", json.dumps({"dependencies": [{"vulns": []}]}))
    return root


@pytest.fixture
def fake_allure(tmp_path: Path) -> tuple[list[str], Path]:
    """An Allure stand-in that records its call and writes output/index.html with the given body."""
    record = tmp_path / "allure-call.json"
    script = tmp_path / "fake_allure.py"
    script.write_text(
        textwrap.dedent(f"""
            import json, os, sys
            from pathlib import Path
            arguments = sys.argv[1:]
            output = Path(arguments[arguments.index("--output") + 1])
            inputs = [a for a in arguments[1:arguments.index("--config")]]
            Path({str(record)!r}).write_text(json.dumps({{
                "arguments": arguments,
                "inputs": {{i: sorted(p.name for p in Path(i).iterdir()) for i in inputs}},
                "no_analytics": os.environ.get("ALLURE_NO_ANALYTICS"),
            }}))
            output.mkdir(parents=True, exist_ok=True)
            (output / "index.html").write_text(os.environ.get("FAKE_ALLURE_BODY", "<html><body>allure</body></html>"))
        """),
        encoding="utf-8",
    )
    return [sys.executable, str(script)], record


@pytest.mark.tc(SITE)
def test_site_has_index_badges_and_every_report(reports, tmp_path, fake_allure):
    command, _ = fake_allure
    site = tmp_path / "site"

    problems = site_builder.build_site(reports, site, STAMP, command)

    assert problems == []
    index = (site / "index.html").read_text(encoding="utf-8")
    assert "abc1234" in index
    assert "uncommitted" in index
    assert "2026-12-17 10:00" in index
    for page in ("allure/index.html", "coverage/index.html", "web-coverage/index.html", "traceability.html",
                 "newman/index.html", "schemathesis.html", "security.html", "screenshots.html"):  # fmt: skip
        assert (site / page).is_file(), page
        assert f'href="{page}"' in index, page
    for badge in ("tests", "coverage-backend", "coverage-web", "traceability", "security"):
        assert (site / "badges" / f"{badge}.svg").is_file()
        assert f'src="badges/{badge}.svg"' in index
    assert "76 passed, 0 failed" in index  # 40 + 10 + 1 + 20 + 5 across the suites (skips not counted as passed)
    assert "89.0%" in index  # backend: (810 + 80) / (900 + 100), lines and branches together
    assert "85.0%" in index  # web: 17 / 20 statements
    assert "1/1 due cases" in index
    assert f"{len(site_builder.SCANNERS)} gates pass" in index


@pytest.mark.tc(SITE)
def test_allure_gets_selenium_results_and_the_other_suites_junit(reports, tmp_path, fake_allure):
    command, record = fake_allure

    site_builder.build_site(reports, tmp_path / "site", STAMP, command)

    call = json.loads(record.read_text(encoding="utf-8"))
    assert call["no_analytics"] == "true"
    assert call["arguments"][0] == "generate"
    assert str(site_builder.ALLURE_CONFIG) in call["arguments"]
    inputs = list(call["inputs"].values())
    assert ["x-result.json"] in inputs  # Selenium's own Allure results, with screenshots
    junit_files = next(files for files in inputs if files != ["x-result.json"])
    assert junit_files == [
        "junit-backend-tests.xml",
        "junit-schemathesis.xml",
        "junit-web-tests.xml",
        "newman-junit.xml",
    ]
    assert not (reports / ".allure-junit").exists()  # the scratch input is removed


@pytest.mark.tc(SITE)
def test_missing_reports_say_not_run_never_passed(tmp_path, fake_allure):
    command, _ = fake_allure
    empty = tmp_path / "reports"
    empty.mkdir()
    site = tmp_path / "site"

    problems = site_builder.build_site(empty, site, STAMP, command)

    assert problems == ["no test results to put in Allure"]
    index = (site / "index.html").read_text(encoding="utf-8")
    assert "passed" not in index.replace("counts as passed", "")
    assert index.count("not run") >= len(site_builder.SUITES) + 5  # every suite row and every badge
    assert "(not built)" in index  # links to reports that do not exist are not links
    security = (site / "security.html").read_text(encoding="utf-8")
    assert security.count("not run") == len(site_builder.SCANNERS)
    for badge in site_builder.badges(empty).values():
        assert badge[1:] == ("not run", site_builder.GREY)


@pytest.mark.tc(SITE)
def test_failures_turn_badges_red(reports, tmp_path):
    write(reports / "junit" / "web-tests.xml", junit(9, failed=1))
    write(reports / "junit" / "trivy.xml", junit(0, failed=1))
    write(reports / "coverage.xml", '<coverage lines-valid="100" lines-covered="50"/>')
    trace = json.loads((reports / "traceability.json").read_text(encoding="utf-8"))
    write(reports / "traceability.json", json.dumps({**trace, "problems": ["X-001 | - | due case without test"]}))

    badges = site_builder.badges(reports)

    assert badges["tests"] == ("tests", "75 passed, 1 failed", site_builder.RED)
    assert badges["coverage-backend"] == ("backend coverage", "50.0%", site_builder.RED)
    assert badges["traceability"] == ("traceability", "1 problems", site_builder.RED)
    assert badges["security"] == ("security", f"1 of {len(site_builder.SCANNERS)} gates fail", site_builder.RED)


@pytest.mark.tc(SITE)
def test_build_fails_without_allure_or_when_allure_fails(reports, tmp_path):
    assert site_builder.build_site(reports, tmp_path / "a", STAMP, None) == [
        "Allure is not installed: run `make evidence-tools` (npm ci in tools/allure)"
    ]
    assert (tmp_path / "a" / "index.html").is_file()  # the rest of the site is still written

    failing = [sys.executable, "-c", "import sys; print('bad results'); sys.exit(3)"]
    (problem,) = site_builder.build_site(reports, tmp_path / "b", STAMP, failing)
    assert problem.startswith("allure generate failed (exit 3)")
    assert "bad results" in problem


@pytest.mark.tc(OFFLINE)
@pytest.mark.parametrize(
    "text",
    [
        '<script src="https://cdn.example/jquery.js"></script>',
        "<script async src=//cdn.example/a.js></script>",
        '<link rel="stylesheet" href="https://cdn.example/b.css">',
        '<link rel="icon" href="http://cdn.example/favicon.ico">',
        '<img alt="x" src="https://img.example/logo.png">',
        "<style>@import url('https://fonts.example/css');</style>",
        '<div style="background: url(https://img.example/bg.png)"></div>',
        "<script>gtag('config', 'G-123')</script>",
        '<script src="https://www.googletagmanager.com/gtag/js?id=G-1"></script>',
    ],
)
def test_remote_loads_are_found(text):
    assert site_builder.remote_loads(text)


@pytest.mark.tc(OFFLINE)
def test_links_and_local_files_are_not_remote_loads():
    text = (
        '<a href="https://coverage.readthedocs.io">coverage.py</a><img src="badges/tests.svg">'
        '<script src="app.js"></script><link rel="stylesheet" href="style.css">'
        '<svg xmlns="http://www.w3.org/2000/svg"></svg>'
    )
    assert site_builder.remote_loads(text) == []
    assert site_builder.remote_loads(site_builder.badge_svg("tests", "1 passed", site_builder.GREEN)) == []


@pytest.mark.tc(OFFLINE)
def test_newman_htmlextra_copy_keeps_the_content_and_drops_cdn_tags(reports):
    offline = site_builder.offline_newman((reports / "newman" / "index.html").read_text(encoding="utf-8"))

    assert site_builder.remote_loads(offline) == []
    assert "<script" not in offline
    assert "PM-AUTH-002 passed" in offline
    assert "Offline copy of the Newman htmlextra report" in offline


@pytest.mark.tc(OFFLINE)
def test_whole_site_opens_offline(reports, tmp_path, fake_allure):
    command, _ = fake_allure
    site = tmp_path / "site"

    assert site_builder.build_site(reports, site, STAMP, command) == []
    assert site_builder.offline_problems(site) == []


@pytest.mark.tc(OFFLINE)
def test_build_fails_when_a_report_would_load_from_another_host(reports, tmp_path, fake_allure, monkeypatch):
    command, _ = fake_allure
    write(reports / "coverage" / "index.html", '<script src="https://cdn.example/x.js"></script>')
    monkeypatch.setenv("FAKE_ALLURE_BODY", "<script>gtag('config', 'G-LNDJ3J7WT0')</script>")

    problems = site_builder.build_site(reports, tmp_path / "site", STAMP, command)

    assert "loads from another host: coverage/index.html | https://cdn.example/x.js" in problems
    assert any(p.startswith("loads from another host: allure/index.html | analytics:") for p in problems)


@pytest.mark.tc(SITE)
def test_web_coverage_falls_back_to_lcov(tmp_path):
    write(tmp_path / "lcov.info", "SF:a.ts\nLF:10\nLH:9\nend_of_record\nSF:b.ts\nLF:10\nLH:8\n")

    assert site_builder.web_coverage(tmp_path) == pytest.approx(85.0)
    assert site_builder.web_coverage(tmp_path / "missing") is None


@pytest.mark.tc(SITE)
def test_web_coverage_with_nothing_measured_is_not_called_not_run(reports):
    write(reports / "web-coverage" / "clover.xml", '<coverage><project><metrics statements="0"/></project></coverage>')

    assert site_builder.badges(reports)["coverage-web"] == ("web coverage", "0 files measured", site_builder.GREY)
