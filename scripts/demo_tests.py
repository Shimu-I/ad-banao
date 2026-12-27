#!/usr/bin/env python3
"""Evaluator mode (P0-10): run every test suite in order with clear banners, then build the evidence bundle.

    make demo-tests                                  # Linux/macOS (uses .venv/bin/python)
    .venv/Scripts/python scripts/demo_tests.py       # Windows
    python scripts/demo_tests.py --headless          # CI: Selenium without a window

Order: unit tests (pytest -v, HTML report) -> API tests (backend/tests/integration) with coverage HTML -> Postman
collection with Newman -> Selenium journeys in a visible Chrome (slow-mo 300 ms) -> reports/index.html, which
links every report with the commit and date, and reports/summary.md. A failing suite does not stop the next one;
the exit code is 1 if anything failed.

Newman needs the app at --base-url (default http://localhost:8000, email off) and Selenium at --selenium-url (default
http://localhost:8001, APP_ENV=test with a mail sink; compose.test.yml runs both). For each that does not answer, a
throw-away local API is started (SQLite under reports/.demo-<port>/, AI_FAKE=true, no keys) and stopped at the end.
Everything works offline once the stacks are up.
"""

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from http import HTTPStatus
from pathlib import Path

from defusedxml import ElementTree as SafeET

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"

# (title, JUnit file, main HTML report) in the order they run and appear in the index.
SUITES = [
    ("Unit tests", "junit/unit.xml", "pytest/unit.html"),
    ("API tests", "junit/api.xml", "pytest/api.html"),
    ("Postman (Newman)", "newman/junit.xml", "newman/index.html"),
    ("Selenium journeys", "junit/e2e.xml", "e2e/report.html"),
]


@dataclass
class Counts:
    """Test totals of one suite."""

    passed: int = 0
    failed: int = 0
    skipped: int = 0
    seconds: float = 0.0
    failures: list[str] = field(default_factory=list)


def junit_counts(path: Path) -> Counts | None:
    """Pass, fail and skip counts from a JUnit XML file, or None when the suite did not run."""
    if not path.is_file():
        return None
    root = SafeET.parse(path).getroot()
    counts = Counts()
    for suite in root.iter("testsuite"):
        counts.seconds += float(suite.get("time") or 0)
    for case in root.iter("testcase"):
        problem = case.find("failure")
        if problem is None:
            problem = case.find("error")
        if problem is not None:
            counts.failed += 1
            name = ".".join(filter(None, [case.get("classname"), case.get("name")]))
            counts.failures.append(
                f"{name}: {(problem.get('message') or '').splitlines()[0][:150]}" if problem.get("message") else name
            )
        elif case.find("skipped") is not None:
            counts.skipped += 1
        else:
            counts.passed += 1
    return counts


def _status(counts: Counts | None) -> str:
    if counts is None:
        return "not run"
    return f"{counts.passed} passed, {counts.failed} failed, {counts.skipped} skipped ({counts.seconds:.0f} s)"


# (metric key, label, unit) in the order they appear in the SonarQube section.
SONAR_MEASURES = [
    ("bugs", "Bugs", ""),
    ("vulnerabilities", "Vulnerabilities", ""),
    ("code_smells", "Code smells", ""),
    ("security_hotspots", "Security hotspots", ""),
    ("coverage", "Coverage", "%"),
    ("duplicated_lines_density", "Duplication", "%"),
    ("ncloc", "Lines of code", ""),
    ("tests", "Tests", ""),
]
SONAR_RATINGS = [
    ("reliability_rating", "Reliability"),
    ("security_rating", "Security"),
    ("sqale_rating", "Maintainability"),
]


def _rating(value: str) -> str:
    """Sonar sends ratings as 1.0..5.0; the dashboard shows them as A..E."""
    try:
        return "ABCDE"[int(float(value)) - 1]
    except (ValueError, IndexError):
        return "-"


def sonar_section(reports: Path) -> str:
    """The SonarQube block from reports/sonar/summary.json (written by scripts/sonar_report.py after `make sonar`)."""
    path = reports / "sonar" / "summary.json"
    if not path.is_file():
        return "<p>No scan yet: run <code>make sonar</code> (needs <code>make sonar-up</code> once).</p>"
    data = json.loads(path.read_text(encoding="utf-8"))
    measures = data.get("measures", {})
    gate = str(data.get("gate", "NONE"))
    gate_class = "ok" if gate == "OK" else "bad"
    gate_text = {"OK": "PASSED", "ERROR": "FAILED"}.get(gate, gate)
    cells = [
        f"<tr><td>{html.escape(label)}</td>"
        f"<td>{html.escape(str(measures.get(key, '-')))}{unit if key in measures else ''}</td></tr>"
        for key, label, unit in SONAR_MEASURES
    ]
    cells += [
        f"<tr><td>{html.escape(label)} rating</td><td>{_rating(str(measures.get(key, '')))}</td></tr>"
        for key, label in SONAR_RATINGS
    ]
    conditions = "".join(
        f'<tr class="{"ok" if c.get("status") == "OK" else "bad"}"><td>{html.escape(str(c.get("metric", "")))}</td>'
        f"<td>{html.escape(str(c.get('actual', '')))}</td><td>{html.escape(str(c.get('comparator', '')))} "
        f"{html.escape(str(c.get('threshold', '')))}</td><td>{html.escape(str(c.get('status', '')))}</td></tr>"
        for c in data.get("conditions", [])
    )
    dashboard = html.escape(str(data.get("dashboard", "")))
    return (
        f'<table><tr class="{gate_class}"><td>Quality Gate</td><td><strong>{html.escape(gate_text)}</strong></td></tr>'
        f"{''.join(cells)}</table>"
        f"<p>Analysed {html.escape(str(data.get('analysis_date', '')))} · "
        f'live dashboard (needs <code>make sonar-up</code>): <a href="{dashboard}">{dashboard}</a> · '
        f'<a href="sonar/summary.json">sonar/summary.json</a></p>'
        + (
            "<h3>Quality Gate conditions (new code)</h3><table><tr><th>Metric</th><th>Value</th><th>Fails when</th>"
            f"<th>Status</th></tr>{conditions}</table>"
            if conditions
            else ""
        )
    )


def build_index(reports: Path, commit: str, dirty: bool, when: str) -> str:
    """A static page (no scripts, no network) linking every report, with the screenshots of each Selenium case."""
    rows = []
    for title, junit, report in SUITES:
        counts = junit_counts(reports / junit)
        ok = counts is not None and counts.failed == 0
        rows.append(
            f'<tr class="{"ok" if ok else "bad"}"><td>{html.escape(title)}</td><td>{html.escape(_status(counts))}</td>'
            f'<td><a href="{report}">{html.escape(report)}</a></td></tr>'
        )
    extra = [
        ("Coverage (unit + API)", "coverage/index.html"),
        ("Newman console output (opens offline)", "newman/cli.txt"),
        ("Summary", "summary.md"),
    ]
    links = "".join(f'<li><a href="{href}">{html.escape(label)}</a></li>' for label, href in extra)
    galleries = []
    for case in sorted(p for p in (reports / "e2e").glob("*") if p.is_dir()):
        shots = sorted(case.glob("*.png"))
        if shots:
            images = "".join(
                f'<figure><a href="e2e/{case.name}/{s.name}">'
                f'<img src="e2e/{case.name}/{s.name}" alt="{html.escape(s.stem)}"></a>'
                f"<figcaption>{html.escape(s.stem)}</figcaption></figure>"
                for s in shots
            )
            galleries.append(f'<h3>{html.escape(case.name)}</h3><div class="shots">{images}</div>')
    state = "with uncommitted changes" if dirty else "clean"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>AdBanao test evidence</title>
<style>
body {{ font: 15px/1.5 system-ui, sans-serif; margin: 2rem auto; max-width: 70rem; padding: 0 1rem; color: #1c2b22; }}
table {{ border-collapse: collapse; width: 100%; }}
td, th {{ border: 1px solid #ccd; padding: .4rem .6rem; text-align: left; }}
tr.ok td:first-child {{ border-left: 6px solid #2e7d32; }} tr.bad td:first-child {{ border-left: 6px solid #c62828; }}
.shots {{ display: flex; flex-wrap: wrap; gap: .6rem; }} figure {{ margin: 0; width: 15rem; }}
img {{ width: 100%; border: 1px solid #ccd; }} figcaption {{ font-size: .8rem; }}
</style></head><body>
<h1>AdBanao test evidence</h1>
<p>Commit <code>{html.escape(commit)}</code> ({state}) · built {html.escape(when)}</p>
<h2>Suites</h2>
<table><tr><th>Suite</th><th>Result</th><th>Report</th></tr>{"".join(rows)}</table>
<h2>SonarQube</h2>{sonar_section(reports)}
<h2>More</h2><ul>{links}</ul>
<h2>Selenium screenshots, one per step</h2>{"".join(galleries) or "<p>None yet.</p>"}
</body></html>
"""


def build_summary(reports: Path) -> str:
    """reports/summary.md: one row per suite and the first 10 failures (kept under 40 lines)."""
    lines = ["# Test summary", "", "| Suite | Passed | Failed | Skipped | Seconds |", "|---|---|---|---|---|"]
    failures: list[str] = []
    for title, junit, _ in SUITES:
        counts = junit_counts(reports / junit)
        if counts is None:
            lines.append(f"| {title} | - | - | - | not run |")
            continue
        lines.append(f"| {title} | {counts.passed} | {counts.failed} | {counts.skipped} | {counts.seconds:.0f} |")
        failures += [f"- {title}: {f}" for f in counts.failures]
    lines += ["", "## First failures" if failures else "No failures.", *failures[:10]]
    return "\n".join(lines) + "\n"


def banner(text: str) -> None:
    """Print a section heading the audience can see from the back of the room."""
    line = "=" * 78
    print(f"\n{line}\n  {text}\n{line}\n", flush=True)


def run(command: list[str], cwd: Path = ROOT, log: Path | None = None, env: dict | None = None) -> int:
    """Run and stream the output; with `log`, also keep a copy (Newman's console output opens without a network)."""
    print("$ " + " ".join(command), flush=True)
    process = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    copy = log.open("w", encoding="utf-8") if log else None
    for line in process.stdout or ():
        sys.stdout.write(line)
        if copy:
            copy.write(line)
    if copy:
        copy.close()
    return process.wait()


def healthy(base_url: str) -> bool:
    """Whether the API at base_url answers /health with 200."""
    try:
        with urllib.request.urlopen(f"{base_url}/health", timeout=5) as response:
            return response.status == HTTPStatus.OK
    except OSError:
        return False


E2E_ADMIN_EMAILS = "e2e-admin@adbanao.test=e2e-secret-word"
# The test stacks also let in the demo admin that scripts/e2e_admin.py signs in as (development and test only).
STACK_ADMIN_EMAILS = f"{E2E_ADMIN_EMAILS},admin@demo.adbanao.test=banao-demo-secret"
"""The admin of the Selenium stack (same value as compose.test.yml); a test-only word, not a secret."""


def start_local_stack(base_url: str, *, mail: bool = False) -> subprocess.Popen | None:
    """A throw-away API with the built web app, fake AI and a SQLite file, for a demo without Docker or keys.

    With ``mail`` it is the Selenium stack of compose.test.yml: APP_ENV=test, email on and written to a mail sink that
    `GET /test/mail/latest` serves. Without it, email is off (the Newman stack; the
    one Postman case that needs email, PM-AUTH-004, runs at the Selenium stack). Both have the e2e and demo admins by
    ADMIN_EMAILS.
    """
    if not base_url.startswith(("http://localhost", "http://127.0.0.1")):
        return None
    npm = shutil.which("npm")
    if not (ROOT / "web" / "dist" / "index.html").is_file() and npm:
        banner("Building the web app (web/dist is missing)")
        run([npm, "run", "build"], cwd=ROOT / "web")
    port = base_url.rsplit(":", 1)[-1].split("/", maxsplit=1)[0] if base_url.count(":") > 1 else "8000"
    demo = REPORTS / f".demo-{port}"
    shutil.rmtree(demo, ignore_errors=True)
    demo.mkdir(parents=True)
    env = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{(demo / 'demo.db').as_posix()}",
        "APP_ENV": "development",
        "AI_FAKE": "true",
        "UPLOAD_DIR": str(demo / "uploads"),
        "GEMINI_API_KEY": "",
        "GROQ_API_KEY": "",
        "OPENROUTER_API_KEY": "",
        "SENTRY_DSN": "",
        "MAIL_SINK": "",
        "APP_RATE_LIMITS": "false",  # the suites sign up dozens of users from one address
        # Never real email from a test stack, even when .env holds a mail service's keys.
        "MAILJET_API_KEY": "",
        "MAILJET_SECRET_KEY": "",
        "BREVO_API_KEY": "",
        # The e2e admin (Selenium E2E-ADMIN-001, Newman PM-ADMIN-001) and the demo admin (scripts/e2e_admin.py);
        # honoured in development and test only.
        "ADMIN_EMAILS": STACK_ADMIN_EMAILS,
    }
    if mail:
        env |= {
            "APP_ENV": "test",
            "MAIL_SINK": "file",
            "MAIL_SINK_DIR": str(demo / "mail"),
        }
    banner(f"Starting a local API with fake AI{' and a mail sink' if mail else ''} at {base_url}")
    log = (demo / "api.log").open("w", encoding="utf-8")
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", port],
        cwd=ROOT / "backend",
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if healthy(base_url):
            return process
        if process.poll() is not None:
            break
        time.sleep(0.5)  # waiting for a server we just started; there is nothing to wait on explicitly
    process.terminate()
    print(f"The local API did not start; see {demo / 'api.log'}")
    return None


def git_state() -> tuple[str, bool]:
    """The short commit id and whether the working tree has uncommitted changes."""
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain", "--untracked-files=no"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            ).stdout.strip()
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown", False
    return commit, dirty


def main(argv: list[str]) -> int:
    """Run the demo suites in order and print the totals; returns the exit code."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://localhost:8000", help="Newman's stack (email off)")
    parser.add_argument("--selenium-url", default="http://localhost:8001", help="Selenium's stack (mail sink)")
    parser.add_argument("--headless", action="store_true", help="Selenium without a visible window (CI)")
    parser.add_argument("--slowmo", type=int, default=300, help="pause after each Selenium step, in ms")
    args = parser.parse_args(argv)
    base_url = args.base_url.rstrip("/")
    selenium_url = args.selenium_url.rstrip("/")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Newman's tables; a Windows console or file is cp1252
    os.environ["COVERAGE_FILE"] = str(REPORTS / ".coverage")  # keep coverage's working file out of the repo root

    for folder in ("junit", "pytest", "coverage", "newman"):
        shutil.rmtree(REPORTS / folder, ignore_errors=True)
    (REPORTS / "junit").mkdir(parents=True)
    (REPORTS / "newman").mkdir(parents=True)
    results: list[int] = []
    pytest = [sys.executable, "-m", "pytest", "-v", "-p", "no:cacheprovider", "--self-contained-html"]

    banner("1/4  Unit tests (pytest -v)")
    results.append(run([*pytest, "backend/tests/unit", "--html", "reports/pytest/unit.html",
                        "--junitxml", "reports/junit/unit.xml",
                        "--cov=app", "--cov-branch", "--cov-report="]))  # fmt: skip
    banner("2/4  API tests (backend/tests/integration) and coverage")
    results.append(run([*pytest, "backend/tests/integration", "--html", "reports/pytest/api.html",
                        "--junitxml", "reports/junit/api.xml", "--cov=app", "--cov-branch", "--cov-append",
                        "--cov-report=html:reports/coverage", "--cov-report=term"]))  # fmt: skip

    stacks = [stack for url, mail in ((base_url, False), (selenium_url, True)) if not healthy(url)
              for stack in [start_local_stack(url, mail=mail)] if stack is not None]  # fmt: skip
    try:
        banner("3/4  Postman collection (Newman)")
        npm = shutil.which("npm")
        if npm and healthy(base_url) and healthy(selenium_url):
            command = [npm, "run", "-s", "test:api", "--", "--color", "on", "--env-var", f"base_url={base_url}",
                       "--env-var", f"mail_url={selenium_url}"]  # fmt: skip
            results.append(run(command, cwd=ROOT / "web", log=REPORTS / "newman" / "cli.txt"))
        else:
            print(f"Skipped: npm is missing or nothing answers at {base_url} or {selenium_url}")
            results.append(1)

        banner("4/4  Selenium journeys" + ("" if args.headless else " (visible Chrome, slow-mo)"))
        e2e = [
            *pytest,
            "tests/e2e",
            "--base-url",
            selenium_url,
            "--html",
            "reports/e2e/report.html",
            "--junitxml",
            "reports/junit/e2e.xml",
        ]
        if not args.headless:
            e2e += ["--headed", "--slowmo", str(args.slowmo)]
        results.append(run(e2e))
    finally:
        for stack in stacks:
            stack.terminate()
            stack.wait(timeout=30)

    commit, dirty = git_state()
    (REPORTS / "index.html").write_text(
        build_index(REPORTS, commit, dirty, datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")), encoding="utf-8"
    )
    summary = build_summary(REPORTS)
    (REPORTS / "summary.md").write_text(summary, encoding="utf-8")
    banner("Evidence bundle: reports/index.html")
    print(summary)
    return 0 if all(code == 0 for code in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
