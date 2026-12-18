#!/usr/bin/env python3
"""Evidence site (P1-18; LINT-ALL-020, LINT-ALL-021): turn reports/ into reports/site/, a folder that opens from disk.

    python scripts/evidence_site.py      # make evidence-site: from the reports already in reports/
    make evidence                        # verify full + e2e first (scripts/verify.py), then this

reports/site/ holds:
    index.html          commit, date, badges, one row per test suite and per security scanner, links to everything
    allure/index.html   one Allure report (a single file) of the backend, web, Schemathesis, Newman and Selenium
                        results; Selenium steps carry their screenshots and axe results. History across runs is kept
                        in reports/allure-history.jsonl (settings: tools/allure/allurerc.mjs)
    coverage/, web-coverage/, traceability.html, newman/index.html, schemathesis.html, security.html + security/,
    screenshots.html + e2e/, logs/
    badges/*.svg        the badges as files, for the README link (P8-10)

A report that is missing is shown as "not run", never as passed. The site shows results; it does not judge them (the
verify stages do). The build fails (exit 1) when Allure is not installed (`make evidence-tools`), or when a page
would load a script, style or image from another host or carries an analytics tag: the site must open offline.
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
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from defusedxml import ElementTree as SafeET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import demo_tests

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
ALLURE_DIR = ROOT / "tools" / "allure"
ALLURE_CONFIG = ALLURE_DIR / "allurerc.mjs"

BACKEND_COVERAGE_MINIMUM = 85.0  # scripts/check_coverage.py
WEB_COVERAGE_MINIMUM = 80.0  # web/vite.config.ts thresholds

GREEN, RED, GREY = "#2e7d32", "#c62828", "#6b7280"


@dataclass(frozen=True)
class Suite:
    """A test suite on the index.

    Attributes:
        title: Name on the index.
        junit: JUnit XML under reports/.
        report: Its own report in the site, or "" when Allure is its report.
        into_allure: Whether its JUnit goes into the Allure report (Selenium sends richer Allure results instead).
    """

    title: str
    junit: str
    report: str
    into_allure: bool = True


SUITES = (
    Suite("Backend: unit, integration, API", "junit/backend-tests.xml", "coverage/index.html"),
    Suite("Web: Vitest", "junit/web-tests.xml", "web-coverage/index.html"),
    Suite("Schemathesis (API-FUZZ-001)", "junit/schemathesis.xml", "schemathesis.html"),
    Suite("Postman (Newman)", "newman/junit.xml", "newman/index.html"),
    Suite("Selenium desktop", "junit/selenium.xml", "screenshots.html", into_allure=False),
    Suite("Selenium mobile", "junit/selenium-mobile.xml", "screenshots.html", into_allure=False),
)


@dataclass(frozen=True)
class Scanner:
    """A security gate (docs/testing/security.md): its verify step and the report files it leaves.

    Attributes:
        title: Name on the security page.
        step: The verify step's slug (reports/junit/<step>.xml, reports/logs/<step>.log).
        case: The catalogue case.
        files: Its reports under reports/security/.
    """

    title: str
    step: str
    case: str
    files: tuple[str, ...] = ()


@dataclass(frozen=True)
class Stamp:
    """What the index says about the build.

    Attributes:
        commit: Short commit id.
        dirty: Whether the working tree had uncommitted changes.
        when: Build time.
    """

    commit: str
    dirty: bool
    when: str


SCANNERS = (
    Scanner("Ruff security rules", "ruff-security-rules", "SEC-SCAN-001"),
    Scanner("Semgrep", "semgrep", "SEC-SCAN-002", ("semgrep.sarif", "semgrep.json")),
    Scanner("Exceptions table", "exceptions", "SEC-SCAN-003"),
    Scanner("pip-audit", "pip-audit", "SEC-SCAN-003", ("pip-audit.json",)),
    Scanner("osv-scanner", "osv-scanner", "SEC-SCAN-003", ("osv-scanner.sarif", "osv-scanner.json")),
    Scanner("npm audit", "npm-audit", "SEC-SCAN-004"),
    Scanner("gitleaks (redacted)", "gitleaks", "SEC-SCAN-005", ("gitleaks.sarif",)),
    Scanner("Trivy", "trivy", "SEC-SCAN-006", ("trivy.sarif", "trivy.json")),
    Scanner("ZAP baseline", "zap-baseline", "SEC-SCAN-007", ("zap-baseline.html", "zap-baseline.json")),
    Scanner("ZAP API scan", "zap-api-scan", "SEC-SCAN-008", ("zap-api-scan.html", "zap-api-scan.json")),
    Scanner("Hadolint", "hadolint", "SEC-SCAN-010", ("hadolint.sarif",)),
)

# Loads from another host: a src on any element, stylesheet/icon/preload links, CSS imports and url().
_REMOTE = r"""(?:https?:)?//[^"'\s)>]+"""
REMOTE_LOADS = (
    re.compile(rf"""<(?:script|img|iframe|embed|source|video|audio|input)\b[^>]*?\bsrc\s*=\s*["']?({_REMOTE})""", re.I),
    re.compile(rf"""<link\b[^>]*?\bhref\s*=\s*["']?({_REMOTE})""", re.I),
    re.compile(rf"""@import\s+(?:url\()?\s*["']?({_REMOTE})""", re.I),
    re.compile(rf"""url\(\s*["']?({_REMOTE})""", re.I),
)
ANALYTICS = re.compile(r"googletagmanager\.com|google-analytics\.com|gtag\(\s*['\"]config", re.I)
OFFLINE_CHECKED = {".html", ".htm", ".css", ".svg"}

PAGE_STYLE = """
body { font: 15px/1.5 system-ui, sans-serif; margin: 2rem auto; max-width: 72rem; padding: 0 1rem; color: #1c2b22; }
table { border-collapse: collapse; width: 100%; margin-bottom: 1rem; }
td, th { border: 1px solid #ccd; padding: .35rem .6rem; text-align: left; vertical-align: top; }
tr.ok td:first-child { border-left: 6px solid #2e7d32; } tr.bad td:first-child { border-left: 6px solid #c62828; }
tr.none td:first-child { border-left: 6px solid #9ca3af; }
.badges img { margin-right: .4rem; } pre { white-space: pre-wrap; background: #f5f5f4; padding: .8rem; }
.shots { display: flex; flex-wrap: wrap; gap: .6rem; } figure { margin: 0; width: 15rem; }
.shots img { width: 100%; border: 1px solid #ccd; } figcaption { font-size: .8rem; }
"""


# --- reading the reports ------------------------------------------------------------------------------------------


def backend_coverage(path: Path) -> float | None:
    """Total percent from coverage.py's XML, counted as coverage.py does: lines and branches together.

    Args:
        path: reports/coverage.xml.

    Returns:
        The percent, or None when the file is missing.
    """
    if not path.is_file():
        return None
    root = SafeET.parse(path).getroot()
    valid = int(root.get("lines-valid") or 0) + int(root.get("branches-valid") or 0)
    covered = int(root.get("lines-covered") or 0) + int(root.get("branches-covered") or 0)
    return 100.0 * covered / valid if valid else None


def web_coverage(folder: Path) -> float | None:
    """Statement percent of the web app, from Vitest's clover.xml (or lcov.info lines when a run wrote that instead).

    Args:
        folder: reports/web-coverage.

    Returns:
        The percent, or None when neither file is there or nothing was measured.
    """
    clover = folder / "clover.xml"
    if clover.is_file():
        metrics = SafeET.parse(clover).getroot().find("project/metrics")
        total = int(metrics.get("statements") or 0) if metrics is not None else 0
        covered = int(metrics.get("coveredstatements") or 0) if metrics is not None else 0
        return 100.0 * covered / total if total else None
    lcov = folder / "lcov.info"
    if not lcov.is_file():
        return None
    found = hit = 0
    for line in lcov.read_text(encoding="utf-8").splitlines():
        if line.startswith("LF:"):
            found += int(line[3:])
        elif line.startswith("LH:"):
            hit += int(line[3:])
    return 100.0 * hit / found if found else None


@dataclass(frozen=True)
class Traceability:
    """The traceability gate as reports/traceability.json records it.

    Attributes:
        due: Cases due in the done phases.
        with_tests: Due cases that have at least one test.
        problems: Gate failures (due case without test, test without ID, unknown ID, ...).
    """

    due: int
    with_tests: int
    problems: int


def read_traceability(path: Path) -> Traceability | None:
    """The traceability gate's numbers, or None when scripts/traceability.py has not run.

    Args:
        path: reports/traceability.json.

    Returns:
        The numbers, or None.
    """
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    due = [case for case in data.get("cases", []) if case.get("due")]
    return Traceability(len(due), sum(1 for case in due if case.get("tests")), len(data.get("problems", [])))


def sarif_levels(path: Path) -> Counter[str]:
    """Findings per SARIF level (error, warning, note) over all runs.

    Args:
        path: A SARIF file.

    Returns:
        The counts; empty when the file is missing.
    """
    counts: Counter[str] = Counter()
    if path.is_file():
        for run in json.loads(path.read_text(encoding="utf-8")).get("runs", []):
            counts.update(result.get("level", "warning") for result in run.get("results", []))
    return counts


def zap_risks(path: Path) -> Counter[str]:
    """ZAP alerts per risk (High, Medium, Low, Informational).

    Args:
        path: A ZAP JSON report.

    Returns:
        The counts; empty when the file is missing.
    """
    counts: Counter[str] = Counter()
    if path.is_file():
        for site in json.loads(path.read_text(encoding="utf-8")).get("site", []):
            counts.update(str(alert.get("riskdesc", "Unknown")).split(" ")[0] for alert in site.get("alerts", []))
    return counts


def pip_audit_vulnerabilities(path: Path) -> Counter[str]:
    """Known vulnerabilities pip-audit found in the locked Python packages.

    Args:
        path: reports/security/pip-audit.json.

    Returns:
        {"vulnerabilities": n}; empty when the file is missing.
    """
    if not path.is_file():
        return Counter()
    data = json.loads(path.read_text(encoding="utf-8"))
    return Counter(vulnerabilities=sum(len(d.get("vulns", [])) for d in data.get("dependencies", [])))


def scanner_findings(reports: Path, scanner: Scanner) -> Counter[str]:
    """The raw findings of a scanner, before the gate's exceptions (the gate result is in its JUnit).

    Args:
        reports: The reports folder.
        scanner: The scanner.

    Returns:
        Counts by level or risk.
    """
    counts: Counter[str] = Counter()
    for name in scanner.files:
        path = reports / "security" / name
        if name.endswith(".sarif"):
            counts.update(sarif_levels(path))
        elif name.startswith("zap-") and name.endswith(".json"):
            counts.update(zap_risks(path))
        elif name == "pip-audit.json":
            counts.update(pip_audit_vulnerabilities(path))
    return counts


def run_time(path: Path) -> str:
    """When a report was written, so a stale one is visible.

    Args:
        path: The report.

    Returns:
        "YYYY-MM-DD HH:MM", or "" when missing.
    """
    if not path.is_file():
        return ""
    return datetime.fromtimestamp(path.stat().st_mtime).astimezone().strftime("%Y-%m-%d %H:%M")


# --- badges -------------------------------------------------------------------------------------------------------


def badge_svg(label: str, message: str, color: str) -> str:
    """A flat badge in the shields.io style, drawn locally (no network).

    Args:
        label: Left text.
        message: Right text.
        color: Right background.

    Returns:
        The SVG document.
    """

    def width(text: str) -> int:
        return 10 + round(6.6 * len(text))

    left, right = width(label), width(message)
    label_text, message_text = html.escape(label), html.escape(message)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{left + right}" height="20" role="img" '
        f'aria-label="{label_text}: {message_text}"><title>{label_text}: {message_text}</title>'
        f'<rect width="{left}" height="20" fill="#555"/><rect x="{left}" width="{right}" height="20" fill="{color}"/>'
        f'<g fill="#fff" text-anchor="middle" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11">'
        f'<text x="{left / 2}" y="14">{label_text}</text><text x="{left + right / 2}" y="14">{message_text}</text>'
        f"</g></svg>"
    )


def percent_badge(label: str, value: float | None, minimum: float) -> tuple[str, str, str]:
    """A coverage badge: green at or over the gate, red under it, grey when not run.

    Args:
        label: Badge label.
        value: The percent, or None.
        minimum: The gate.

    Returns:
        (label, message, color).
    """
    if value is None:
        return label, "not run", GREY
    return label, f"{value:.1f}%", GREEN if value >= minimum else RED


def badges(reports: Path) -> dict[str, tuple[str, str, str]]:
    """Every badge on the index, by file name.

    Args:
        reports: The reports folder.

    Returns:
        {name: (label, message, color)}.
    """
    counts = [c for c in (demo_tests.junit_counts(reports / s.junit) for s in SUITES) if c is not None]
    if counts:
        failed = sum(c.failed for c in counts)
        tests = ("tests", f"{sum(c.passed for c in counts)} passed, {failed} failed", RED if failed else GREEN)
    else:
        tests = ("tests", "not run", GREY)

    trace = read_traceability(reports / "traceability.json")
    if trace is None:
        traced = ("traceability", "not run", GREY)
    elif trace.problems:
        traced = ("traceability", f"{trace.problems} problems", RED)
    else:
        traced = ("traceability", f"{trace.with_tests}/{trace.due} due cases", GREEN)

    gates = [demo_tests.junit_counts(reports / "junit" / f"{s.step}.xml") for s in SCANNERS]
    ran = [g for g in gates if g is not None]
    if not ran:
        security = ("security", "not run", GREY)
    elif any(g.failed for g in ran):
        security = ("security", f"{sum(1 for g in ran if g.failed)} of {len(gates)} gates fail", RED)
    elif len(ran) < len(gates):
        security = ("security", f"{len(ran)} of {len(gates)} gates run", GREY)
    else:
        security = ("security", f"{len(gates)} gates pass", GREEN)

    web_badge = percent_badge("web coverage", web_coverage(reports / "web-coverage"), WEB_COVERAGE_MINIMUM)
    if web_badge[1] == "not run" and (reports / "web-coverage" / "clover.xml").is_file():
        web_badge = ("web coverage", "0 files measured", GREY)  # ran, but nothing in its include paths yet
    return {
        "tests": tests,
        "coverage-backend": percent_badge(
            "backend coverage", backend_coverage(reports / "coverage.xml"), BACKEND_COVERAGE_MINIMUM
        ),
        "coverage-web": web_badge,
        "traceability": traced,
        "security": security,
    }


# --- pages --------------------------------------------------------------------------------------------------------


def page(title: str, body: str, *, home_link: bool = True) -> str:
    """A static page: inline style, no scripts.

    Args:
        title: Page title.
        body: HTML body.
        home_link: Whether to start with a link back to the index.

    Returns:
        The document.
    """
    home = '<p><a href="index.html">Evidence home</a></p>' if home_link else ""
    return (
        f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
        f'<meta name="viewport" content="width=device-width, initial-scale=1"><style>{PAGE_STYLE}</style></head>'
        f"<body>{home}<h1>{html.escape(title)}</h1>{body}</body></html>\n"
    )


def _row(cells: Sequence[str], state: str) -> str:
    return f'<tr class="{state}">' + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"


def _state(counts: demo_tests.Counts | None) -> str:
    if counts is None:
        return "none"
    return "bad" if counts.failed else "ok"


def _result(counts: demo_tests.Counts | None) -> str:
    if counts is None:
        return "not run"
    return html.escape(f"{counts.passed} passed, {counts.failed} failed, {counts.skipped} skipped")


def _link(href: str, label: str, site: Path) -> str:
    if not (site / href).exists():
        return f"{html.escape(label)} (not built)"
    return f'<a href="{html.escape(href)}">{html.escape(label)}</a>'


def junit_page(title: str, junit: Path, log: Path) -> str:
    """One row per test case of a JUnit file, then the tool's output (for Schemathesis, which has no HTML report).

    Args:
        title: Page title.
        junit: The JUnit XML.
        log: The step's full output.

    Returns:
        The page.
    """
    if not junit.is_file():
        return page(title, "<p>Not run.</p>")
    rows = []
    for case in SafeET.parse(junit).getroot().iter("testcase"):
        problem = case.find("failure")
        if problem is None:
            problem = case.find("error")
        if problem is not None:
            state, result = "bad", f"failed: {problem.get('message') or ''}"
        elif case.find("skipped") is not None:
            state, result = "none", "skipped"
        else:
            state, result = "ok", "passed"
        rows.append(_row([html.escape(case.get("name") or ""), html.escape(result)], state))
    output = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "(no log)"
    return page(
        title,
        f"<p>Run {html.escape(run_time(junit))}</p><table><tr><th>Case</th><th>Result</th></tr>{''.join(rows)}</table>"
        f"<h2>Output</h2><pre>{html.escape(output)}</pre>",
    )


def security_page(reports: Path) -> str:
    """The security gates: gate result (after the exceptions table), raw findings and the reports.

    Args:
        reports: The reports folder.

    Returns:
        The page.
    """
    rows = []
    for scanner in SCANNERS:
        counts = demo_tests.junit_counts(reports / "junit" / f"{scanner.step}.xml")
        findings = scanner_findings(reports, scanner)
        found = ", ".join(f"{level} {n}" for level, n in sorted(findings.items())) or "-"
        files = [
            f'<a href="security/{name}">{name}</a>' for name in scanner.files if (reports / "security" / name).is_file()
        ]
        if (reports / "logs" / f"{scanner.step}.log").is_file():
            files.append(f'<a href="logs/{scanner.step}.log">output</a>')
        rows.append(
            _row(
                [
                    html.escape(scanner.title),
                    scanner.case,
                    "not run" if counts is None else ("fail" if counts.failed else "pass"),
                    html.escape(run_time(reports / "junit" / f"{scanner.step}.xml")),
                    html.escape(found),
                    " · ".join(files) or "-",
                ],
                _state(counts),
            )
        )
    return page(
        "Security scans",
        "<p>Gate = the result after the dated exceptions in docs/testing/security.md (scripts/security_gate.py). "
        "Findings = what the tool reported before the exceptions; SARIF levels or ZAP risks.</p>"
        "<table><tr><th>Scanner</th><th>Case</th><th>Gate</th><th>Run</th><th>Findings</th><th>Reports</th></tr>"
        f"{''.join(rows)}</table>",
    )


def screenshots_page(e2e: Path) -> str:
    """Every Selenium step's screenshot, grouped by case.

    Args:
        e2e: reports/e2e (one folder per case and profile).

    Returns:
        The page.
    """
    groups = []
    for case in sorted(p for p in e2e.glob("*") if p.is_dir()) if e2e.is_dir() else []:
        shots = sorted(case.glob("*.png"))
        if shots:
            figures = "".join(
                f'<figure><a href="e2e/{case.name}/{shot.name}"><img src="e2e/{case.name}/{shot.name}" '
                f'alt="{html.escape(shot.stem)}" loading="lazy"></a><figcaption>{html.escape(shot.stem)}</figcaption>'
                f"</figure>"
                for shot in shots
            )
            groups.append(f'<h2>{html.escape(case.name)}</h2><div class="shots">{figures}</div>')
    return page("Selenium screenshots, one per step", "".join(groups) or "<p>Not run.</p>")


def index_page(reports: Path, site: Path, stamp: Stamp) -> str:
    """The home page.

    Args:
        reports: The reports folder.
        site: The site folder (already holding the copied reports, so links to missing ones say "not built").
        stamp: Commit and build time.

    Returns:
        The page.
    """
    badge_images = "".join(
        f'<img src="badges/{name}.svg" alt="{html.escape(label)}: {html.escape(message)}">'
        for name, (label, message, _) in badges(reports).items()
    )
    suites = []
    for suite in SUITES:
        counts = demo_tests.junit_counts(reports / suite.junit)
        suites.append(
            _row(
                [
                    html.escape(suite.title),
                    _result(counts),
                    html.escape(run_time(reports / suite.junit)),
                    _link(suite.report, suite.report, site),
                ],
                _state(counts),
            )
        )
    links = [
        ("allure/index.html", "Allure: every suite in one report (screenshots, axe results, history)"),
        ("traceability.html", "Traceability: catalogue case -> tests -> last result"),
        ("coverage/index.html", "Backend coverage (branch)"),
        ("web-coverage/index.html", "Web coverage (Vitest)"),
        ("newman/index.html", "Postman collection run (Newman htmlextra)"),
        ("schemathesis.html", "Schemathesis (API fuzzing against the OpenAPI schema)"),
        ("security.html", "Security scans (Semgrep, audits, gitleaks, Trivy, Hadolint, ZAP)"),
        ("screenshots.html", "Selenium screenshots, one per step"),
    ]
    state = "with uncommitted changes" if stamp.dirty else "clean"
    return page(
        "AdBanao test evidence",
        f"<p>Commit <code>{html.escape(stamp.commit)}</code> ({state}) · built {html.escape(stamp.when)}</p>"
        f'<p class="badges">{badge_images}</p>'
        "<h2>Reports</h2><ul>"
        + "".join(f"<li>{_link(href, label, site)}</li>" for href, label in links)
        + "</ul><h2>Test suites</h2><table><tr><th>Suite</th><th>Result</th><th>Run</th><th>Report</th></tr>"
        f"{''.join(suites)}</table>"
        f"<h2>SonarQube</h2>{demo_tests.sonar_section(reports)}"
        "<p>Rebuild: <code>make evidence</code> (all suites, then this site) or <code>make evidence-site</code> "
        "(this site from the reports already on disk). A suite that did not run says so; nothing missing counts as "
        "passed.</p>",
        home_link=False,
    )


# --- Allure -------------------------------------------------------------------------------------------------------


def allure_command() -> list[str] | None:
    """The Allure 3 CLI from tools/allure (make evidence-tools), or None when not installed."""
    binary = ALLURE_DIR / "node_modules" / ".bin" / ("allure.cmd" if os.name == "nt" else "allure")
    return [str(binary)] if binary.is_file() else None


def build_allure(reports: Path, site: Path, command: Sequence[str]) -> str | None:
    """One single-file Allure report from the Selenium Allure results and the other suites' JUnit XML.

    Args:
        reports: The reports folder.
        site: The site folder; the report goes to site/allure/.
        command: How to run the Allure CLI.

    Returns:
        None, or why the report could not be built.
    """
    junit = reports / ".allure-junit"
    shutil.rmtree(junit, ignore_errors=True)
    junit.mkdir(parents=True)
    for suite in SUITES:
        if suite.into_allure and (reports / suite.junit).is_file():
            shutil.copyfile(reports / suite.junit, junit / suite.junit.replace("/", "-"))
    inputs = [str(path) for path in (reports / "allure-results", junit) if path.is_dir() and any(path.iterdir())]
    if not inputs:
        return "no test results to put in Allure"
    output = site / "allure"
    done = subprocess.run(
        [*command, "generate", *inputs, "--config", str(ALLURE_CONFIG), "--output", str(output), "--clean"],
        cwd=ROOT,
        env={**os.environ, "ALLURE_NO_ANALYTICS": "true"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    shutil.rmtree(junit, ignore_errors=True)
    if done.returncode != 0 or not (output / "index.html").is_file():
        last = (done.stdout + done.stderr).strip().splitlines()[-3:]
        return f"allure generate failed (exit {done.returncode}): {' / '.join(last)}"
    return None


# --- offline check ------------------------------------------------------------------------------------------------


def remote_loads(text: str) -> list[str]:
    """What a page would fetch from another host, and any analytics tag (plain links to other sites are fine).

    Args:
        text: An HTML, CSS or SVG document.

    Returns:
        The offending URLs or markers.
    """
    found = [match.group(1) for pattern in REMOTE_LOADS for match in pattern.finditer(text)]
    found += [f"analytics: {match.group(0)}" for match in ANALYTICS.finditer(text)]
    # The badges' own namespace is an identifier, not a load.
    return [item for item in found if item != "http://www.w3.org/2000/svg"]


def offline_problems(site: Path) -> list[str]:
    """Every remote load in the site's pages, as `file | url`.

    Args:
        site: The site folder.

    Returns:
        One line per problem; empty when the site opens offline.
    """
    return [
        f"{path.relative_to(site).as_posix()} | {url}"
        for path in sorted(site.rglob("*"))
        if path.suffix.lower() in OFFLINE_CHECKED and path.is_file()
        for url in remote_loads(path.read_text(encoding="utf-8", errors="replace"))
    ]


# --- build --------------------------------------------------------------------------------------------------------

COPIES = (  # (from reports/, to site/)
    ("coverage", "coverage"),
    ("web-coverage", "web-coverage"),  # Vitest's HTML report sits at the top of its folder
    ("traceability.html", "traceability.html"),
    ("e2e", "e2e"),
    ("sonar/summary.json", "sonar/summary.json"),
)
REMOTE_TAG = re.compile(
    rf"""<script\b[^>]*\bsrc\s*=\s*["']?{_REMOTE}["']?[^>]*>\s*</script>|<link\b[^>]*\bhref\s*=\s*["']?{_REMOTE}[^>]*>""",
    re.I,
)
INLINE_SCRIPT = re.compile(r"<script\b[^>]*>.*?</script>", re.I | re.S)
NEWMAN_NOTE = (
    '<p style="background:#fff3cd;padding:.6rem;border:1px solid #e0c36c">Offline copy of the Newman htmlextra report: '
    "its CDN styles and scripts (Bootstrap, jQuery, DataTables) are removed, so every section is expanded and nothing "
    "is fetched. The original, which needs internet for its layout, is reports/newman/index.html.</p>"
)


def offline_newman(text: str) -> str:
    """The htmlextra report without the tags that fetch from CDNs, and without its scripts (they need jQuery).

    The report's content is rendered into the HTML; without Bootstrap's CSS, the collapsed sections and inactive tabs
    are simply shown.

    Args:
        text: reports/newman/index.html.

    Returns:
        A copy that opens offline.
    """
    text = INLINE_SCRIPT.sub("", REMOTE_TAG.sub("", text))
    return re.sub(r"(<body\b[^>]*>)", rf"\1{NEWMAN_NOTE}", text, count=1, flags=re.I)


def copy_reports(reports: Path, site: Path) -> None:
    """Copy the tools' own reports into the site (whatever exists; missing ones show as "not run").

    Args:
        reports: The reports folder.
        site: The site folder.
    """
    files = [(source, target) for source, target in COPIES if (reports / source).is_file()]
    files += [
        (f"security/{name}", f"security/{name}")
        for scanner in SCANNERS
        for name in scanner.files
        if (reports / "security" / name).is_file()
    ]
    files += [
        (f"logs/{step}.log", f"logs/{step}.log")
        for step in [*(s.step for s in SCANNERS), "schemathesis"]
        if (reports / "logs" / f"{step}.log").is_file()
    ]
    for source, target in COPIES:
        if (reports / source).is_dir():
            shutil.copytree(reports / source, site / target)
    for source, target in files:
        (site / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(reports / source, site / target)
    newman = reports / "newman" / "index.html"
    if newman.is_file():
        (site / "newman").mkdir(exist_ok=True)
        (site / "newman" / "index.html").write_text(
            offline_newman(newman.read_text(encoding="utf-8", errors="replace")), encoding="utf-8"
        )


def build_site(reports: Path, site: Path, stamp: Stamp, allure: Sequence[str] | None) -> list[str]:
    """Write the whole site.

    Args:
        reports: The reports folder.
        site: The site folder (replaced).
        stamp: Commit and build time for the index.
        allure: How to run the Allure CLI, or None when it is not installed.

    Returns:
        Problems that make the build fail; empty on success.
    """
    shutil.rmtree(site, ignore_errors=True)
    site.mkdir(parents=True)
    copy_reports(reports, site)
    problems = []
    error = (
        build_allure(reports, site, allure)
        if allure
        else "Allure is not installed: run `make evidence-tools` (npm ci in tools/allure)"
    )
    if error:
        problems.append(error)

    (site / "badges").mkdir()
    for name, (label, message, color) in badges(reports).items():
        (site / "badges" / f"{name}.svg").write_text(badge_svg(label, message, color), encoding="utf-8")
    pages = {
        "schemathesis.html": junit_page(
            "Schemathesis (API-FUZZ-001)", reports / "junit" / "schemathesis.xml", reports / "logs" / "schemathesis.log"
        ),
        "security.html": security_page(reports),
        "screenshots.html": screenshots_page(reports / "e2e"),
    }
    for name, text in pages.items():
        (site / name).write_text(text, encoding="utf-8")
    (site / "index.html").write_text(index_page(reports, site, stamp), encoding="utf-8")
    return problems + [f"loads from another host: {line}" for line in offline_problems(site)]


def main(argv: list[str] | None = None) -> int:
    """Build reports/site/ and print where it is; return 1 when the build failed.

    Args:
        argv: Command-line arguments (default: sys.argv[1:]).

    Returns:
        The exit code.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--reports", type=Path, default=REPORTS)
    parser.add_argument("--site", type=Path, default=None, help="default: <reports>/site")
    arguments = parser.parse_args(argv)
    reports = arguments.reports.resolve()
    site = (arguments.site or reports / "site").resolve()
    commit, dirty = demo_tests.git_state()
    when = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    problems = build_site(reports, site, Stamp(commit, dirty, when), allure_command())
    for problem in problems:
        print(f"evidence site: {problem}", file=sys.stderr)
    print(f"evidence site: {site / 'index.html'}" + (" (incomplete)" if problems else ""))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
