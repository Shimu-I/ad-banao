#!/usr/bin/env python3
"""Evaluator mode (P0-10): run every test suite in order with clear banners, then build the evidence bundle.

    make demo-tests                                  # Linux/macOS (uses .venv/bin/python)
    .venv/Scripts/python scripts/demo_tests.py       # Windows
    python scripts/demo_tests.py --headless          # CI: Selenium without a window

Order: unit tests (pytest -v, HTML report) -> API tests (backend/tests/integration) with coverage HTML -> Postman
collection with Newman -> Selenium journeys in a visible Chrome (slow-mo 300 ms) -> reports/index.html, which
links every report with the commit and date, and reports/summary.md. A failing suite does not stop the next one;
the exit code is 1 if anything failed.

Newman and Selenium need the app running at --base-url (default http://localhost:8000). If nothing answers there, a
throw-away local API is started (SQLite under reports/.demo/, AI_FAKE=true, no keys) and stopped at the end. Everything
works offline once the stack is up.
"""

import argparse
import html
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime
from http import HTTPStatus
from pathlib import Path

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
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    seconds: float = 0.0
    failures: list[str] = field(default_factory=list)


def junit_counts(path: Path) -> Counts | None:
    """Pass, fail and skip counts from a JUnit XML file, or None when the suite did not run."""
    if not path.is_file():
        return None
    root = ET.parse(path).getroot()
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
    try:
        with urllib.request.urlopen(f"{base_url}/health", timeout=5) as response:
            return response.status == HTTPStatus.OK
    except OSError:
        return False


def start_local_stack(base_url: str) -> subprocess.Popen | None:
    """A throw-away API with the built web app, fake AI and a SQLite file, for a demo without Docker or keys."""
    if not base_url.startswith(("http://localhost", "http://127.0.0.1")):
        return None
    npm = shutil.which("npm")
    if not (ROOT / "web" / "dist" / "index.html").is_file() and npm:
        banner("Building the web app (web/dist is missing)")
        run([npm, "run", "build"], cwd=ROOT / "web")
    demo = REPORTS / ".demo"
    shutil.rmtree(demo, ignore_errors=True)
    demo.mkdir(parents=True)
    port = base_url.rsplit(":", 1)[-1].split("/", maxsplit=1)[0] if base_url.count(":") > 1 else "8000"
    env = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{(demo / 'demo.db').as_posix()}",
        "APP_ENV": "development",
        "AI_FAKE": "true",
        "UPLOAD_DIR": str(demo / "uploads"),
        "GEMINI_API_KEY": "",
        "GROQ_API_KEY": "",
    }
    banner(f"Starting a local API with fake AI at {base_url}")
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
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--headless", action="store_true", help="Selenium without a visible window (CI)")
    parser.add_argument("--slowmo", type=int, default=300, help="pause after each Selenium step, in ms")
    args = parser.parse_args(argv)
    base_url = args.base_url.rstrip("/")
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

    stack = None if healthy(base_url) else start_local_stack(base_url)
    try:
        banner("3/4  Postman collection (Newman)")
        npm = shutil.which("npm")
        if npm and healthy(base_url):
            command = [npm, "run", "-s", "test:api", "--", "--color", "on", "--env-var", f"base_url={base_url}"]
            results.append(run(command, cwd=ROOT / "web", log=REPORTS / "newman" / "cli.txt"))
        else:
            print("Skipped: npm is missing or nothing answers at " + base_url)
            results.append(1)

        banner("4/4  Selenium journeys" + ("" if args.headless else " (visible Chrome, slow-mo)"))
        e2e = [
            *pytest,
            "tests/e2e",
            "--base-url",
            base_url,
            "--html",
            "reports/e2e/report.html",
            "--junitxml",
            "reports/junit/e2e.xml",
        ]
        if not args.headless:
            e2e += ["--headed", "--slowmo", str(args.slowmo)]
        results.append(run(e2e))
    finally:
        if stack is not None:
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
