"""One runner for every check, the same locally and in CI (docs/testing/README.md section 5; P1-12).

    python scripts/verify.py fast        # make verify-fast: format, lint, types, contracts, affected tests (< 60 s)
    python scripts/verify.py full        # make verify: fast + all tests with coverage, audits, traceability
    python scripts/verify.py e2e         # make verify-e2e: Newman, Selenium desktop and mobile (compose.test.yml)
    python scripts/verify.py security    # make verify-security: the SEC-SCAN scanners
    python scripts/verify.py evidence    # make evidence: full + e2e, then the site in reports/site/ (P1-18)
    python scripts/verify.py demo        # make demo-tests: evaluator mode (scripts/demo_tests.py, visible browser)
    python scripts/verify.py fast --list # show the steps of a stage without running them

Every step writes JUnit XML under reports/ (tools that have no JUnit output get one written from their findings) and its
full output to reports/logs/<step>.log. The run ends with reports/summary.md, under 40 lines: one row per step and the
first 10 failures as `ID | file:line | reason`. The exit code is 1 when any step failed.

A step whose tool arrives with a later task (for example Semgrep with P1-17) is listed as pending until that task
is `done` in docs/agent/TASKS.md; from then on it runs, and a missing tool fails it.

The full stage runs the backend tests on PostgreSQL when Docker is available (`docker compose up db`), otherwise on
SQLite, and says so in a warning line. The e2e stage uses stacks that already answer at --base-url (Newman, email off)
and --selenium-url (mail sink); missing ones come from compose.test.yml when Docker is available, else from throw-away
local APIs.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from defusedxml import ElementTree as SafeET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import demo_tests

ROOT = Path(__file__).resolve().parents[1]
STAGES = ("fast", "full", "e2e", "security", "evidence", "demo")
SUMMARY_LINES = 40
LISTED_FAILURES = 10
REASON_LENGTH = 120
POSTGRES_URL = "postgresql://adbanao:adbanao@localhost:{port}/adbanao_test"  # compose.yml db, port from DB_PORT
TASK_ROW = re.compile(r"^\|\s*(P\d+-\d+)\s*\|\s*([a-z]+)\s*\|", re.MULTILINE)
CASE_IN_NAME = re.compile(r"\[([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{3}(?:,\s*[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{3})*)\]")
TRACEABILITY_LINE = re.compile(
    r"^(?P<case>[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{3}|-) \| (?P<location>[^|]+?) \| (?P<reason>.+)$"
)
REFORMAT_LINE = re.compile(r"^Would reformat: (?P<file>\S+)$")
PRETTIER_LINE = re.compile(r"^\[warn\] (?P<file>[^\s:]+\.[A-Za-z]+)$")  # prettier --check: one file per line
ARROW_LINE = re.compile(r"^-->\s+(?P<file>\S+?):(?P<line>\d+)(?::\d+)?$")  # ruff full output: reason on the line above
PAREN_LINE = re.compile(r"^(?P<file>[^\s()]+)\((?P<line>\d+),\d+\): (?P<reason>.+)$")
COLON_LINE = re.compile(r"^(?P<file>[^\s:]+\.[A-Za-z0-9]+):(?P<line>\d+)(?::\d+)?:\s*(?P<reason>.+)$")
THIRD_PARTY = re.compile(r"site-packages|node_modules|dist-packages")
SOURCE_LOCATION = re.compile(r"([\w./\\-]+\.(?:py|[cm]?[jt]sx?)):(\d+)")


@dataclass(frozen=True)
class Failure:
    """One line of the summary's failure list."""

    case: str
    location: str
    reason: str


@dataclass
class Step:
    """One command of a stage.

    Attributes:
        name: Shown in the summary; also the file name of its JUnit XML and log.
        command: The command; the first word is looked up on PATH.
        case: The catalogue case the step's findings belong to (`-` when none).
        task: The ledger task that brings the step's tool; until it is done the step is pending.
        cwd: Folder to run in (the repo root when None).
        env: Extra environment variables.
        junit: Where the tool writes JUnit XML itself; None means the runner writes it from the findings.
        ok_codes: Exit codes that count as success (pytest's 5 means "nothing to run" for testmon).
        rerun: Run the failed tests once more to tell flaky from broken (pytest steps; P1-19).
    """

    name: str
    command: list[str]
    case: str = "-"
    task: str | None = None
    cwd: Path | None = None
    env: dict[str, str] = field(default_factory=dict)
    junit: Path | None = None
    ok_codes: frozenset[int] = frozenset({0})
    rerun: bool = False

    @property
    def slug(self) -> str:
        """File-name form of the name."""
        return re.sub(r"[^a-z0-9]+", "-", self.name.lower()).strip("-")


@dataclass
class Counts:
    """Test counts of one step."""

    passed: int = 0
    failed: int = 0
    skipped: int = 0


@dataclass
class Result:
    """What one step did."""

    step: Step
    state: str  # passed, failed or pending
    seconds: float = 0.0
    failures: list[Failure] = field(default_factory=list)
    counts: Counts = field(default_factory=Counts)
    output: str = ""


@dataclass
class Context:
    """Paths and options the stages are built from."""

    root: Path = ROOT
    web: Path = ROOT / "web"
    base_url: str = "http://localhost:8000"
    selenium_url: str = "http://localhost:8001"
    database_url: str = ""

    @property
    def reports(self) -> Path:
        """Where every report goes."""
        return self.root / "reports"


@dataclass(frozen=True)
class Database:
    """Which database the full stage's backend tests use."""

    url: str
    warning: str | None
    from_environment: bool = False  # TEST_DATABASE_URL chose it (CI); then no compose db is started


# --- reading tool output ------------------------------------------------------------------------------------------


def _reason(text: str) -> str:
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    return first[:REASON_LENGTH]


def findings_from_output(case: str, output: str) -> list[Failure]:
    """Failures from a tool's output lines (ruff, mypy, tsc, oxlint, prettier, check_todos, traceability)."""
    failures = []
    previous = ""
    for raw in output.splitlines():
        line = raw.strip()
        if match := ARROW_LINE.match(line):
            failures.append(Failure(case, f"{match.group('file')}:{match.group('line')}", _reason(previous)))
        elif match := TRACEABILITY_LINE.match(line):
            found = match.group("case")
            failures.append(
                Failure(case if found == "-" else found, match.group("location"), _reason(match.group("reason")))
            )
        elif match := REFORMAT_LINE.match(line):
            failures.append(Failure(case, match.group("file"), "would reformat (run make fix)"))
        elif match := PRETTIER_LINE.match(line):
            failures.append(Failure(case, match.group("file"), "would reformat (run cd web && npm run format)"))
        elif match := PAREN_LINE.match(line) or COLON_LINE.match(line):
            failures.append(
                Failure(case, f"{match.group('file')}:{match.group('line')}", _reason(match.group("reason")))
            )
        if line:
            previous = line
    return failures


def read_junit(path: Path) -> tuple[Counts, list[Failure]]:
    """Counts and failures from a JUnit XML file (pytest, Vitest, Newman)."""
    counts = Counts()
    failures = []
    for testcase in SafeET.parse(path).iter("testcase"):
        problem = testcase.find("failure")
        if problem is None:
            problem = testcase.find("error")
        if problem is None:
            if testcase.find("skipped") is not None:
                counts.skipped += 1
            else:
                counts.passed += 1
            continue
        counts.failed += 1
        properties = {item.get("name"): item.get("value") for item in testcase.iter("property")}
        named = CASE_IN_NAME.search(testcase.get("name", ""))
        case = properties.get("tc") or (re.sub(r",\s*", ",", named.group(1)) if named else "-")
        text = f"{problem.get('message') or ''}\n{problem.text or ''}"
        found = SOURCE_LOCATION.findall(text)
        locations = [spot for spot in found if not THIRD_PARTY.search(spot[0])] or found  # our own frame first
        if locations:
            location = "{}:{}".format(*locations[-1])
        elif testcase.get("file"):
            location = f"{testcase.get('file')}:{testcase.get('line', '?')}"
        else:
            location = testcase.get("classname", "-")
        reason = _reason(problem.get("message") or problem.text or "failed")
        failures.append(Failure(case or "-", location.replace("\\", "/"), reason))
    return counts, failures


def write_junit(path: Path, step: Step, result: Result) -> None:
    """JUnit XML for a step whose tool has none: one test case per finding, or one passing case."""
    suite = ET.Element("testsuite", name=step.name, tests=str(max(1, len(result.failures))),
                       failures=str(len(result.failures)), time=f"{result.seconds:.2f}")  # fmt: skip
    if not result.failures:
        ET.SubElement(
            suite, "testcase", classname=step.slug, name=f"[{step.case}] {step.name}" if step.case != "-" else step.name
        )
    for failure in result.failures:
        case = ET.SubElement(suite, "testcase", classname=step.slug, name=f"[{failure.case}] {failure.location}")
        ET.SubElement(case, "failure", message=failure.reason)
    root = ET.Element("testsuites")
    root.append(suite)
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


# --- running ------------------------------------------------------------------------------------------------------


def read_tasks(path: Path) -> dict[str, str]:
    """Task id -> status from the ledger; empty when the ledger is not there (then every step runs)."""
    if not path.exists():
        return {}
    return dict(TASK_ROW.findall(path.read_text(encoding="utf-8")))


def _executable(command: list[str]) -> str | None:
    first = command[0]
    return first if Path(first).is_file() else shutil.which(first)


def run_step(step: Step, reports: Path) -> Result:
    """Run one step, keep its log, read or write its JUnit XML."""
    executable = _executable(step.command)
    if executable is None:
        failure = Failure(step.case, "-", f"{step.command[0]} is not installed")
        result = Result(step, "failed", failures=[failure], counts=Counts(failed=1))
        write_junit(reports / "junit" / f"{step.slug}.xml", step, result)
        return result
    junit = step.junit or reports / "junit" / f"{step.slug}.xml"
    junit.unlink(missing_ok=True)
    started = time.monotonic()
    done = subprocess.run(
        [executable, *step.command[1:]],
        cwd=step.cwd or ROOT,
        env={**os.environ, **step.env},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    seconds = time.monotonic() - started
    output = done.stdout or ""
    log = reports / "logs" / f"{step.slug}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(output, encoding="utf-8")
    ok = done.returncode in step.ok_codes

    if step.junit is not None and junit.exists():
        counts, failures = read_junit(junit)
        if not ok and not failures:
            failures = findings_from_output(step.case, output) or [_last_words(step, output, done.returncode)]
            counts.failed += 1
        return Result(step, "failed" if failures else "passed", seconds, failures, counts, output)

    if step.junit is not None and ok:
        # The tool was asked for JUnit XML and wrote none: its results cannot be trusted or shown.
        failure = Failure(step.case, _relative(junit), "the tool wrote no JUnit XML here (reporter missing?)")
        result = Result(step, "failed", seconds, [failure], Counts(failed=1), output)
        write_junit(reports / "junit" / f"{step.slug}.xml", step, result)
        return result

    failures = [] if ok else findings_from_output(step.case, output) or [_last_words(step, output, done.returncode)]
    result = Result(step, "failed" if failures else "passed", seconds, failures, output=output)
    result.counts = Counts(passed=0 if failures else 1, failed=len(failures))
    write_junit(junit, step, result)
    return result


def _relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _last_words(step: Step, output: str, code: int) -> Failure:
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return Failure(
        step.case, f"reports/logs/{step.slug}.log", (lines[-1] if lines else f"exit code {code}")[:REASON_LENGTH]
    )


# --- flaky tests (P1-19) -------------------------------------------------------------------------------------------

RERUN_LIMIT = 20  # more failures than this is a broken build, not a flaky test: no rerun
FLAKY = "flaky: failed, then passed on rerun; fix it or quarantine it with a REG row"
_RERUN_DROPS = ("--cov", "--testmon", "--clean-alluredir")  # the rerun must not overwrite coverage or Allure results


def failed_tests(path: Path) -> list[dict[str, Any]]:
    """The tests a pytest step recorded as failed (tests.support.rerun, --failed-ids-out)."""
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def rerun_command(command: list[str], failed: Path, rerun_failed: Path, junit: Path) -> list[str]:
    """The step's pytest command limited to its failed tests, without coverage, testmon or Allure output."""
    kept: list[str] = []
    skip_next = False
    for word in command:
        if skip_next:
            skip_next = False
        elif word == "--alluredir":
            skip_next = True
        elif word.startswith(("--junitxml=", "--failed-ids-out=", "--alluredir=")) or word.startswith(_RERUN_DROPS):
            continue
        else:
            kept.append(word)
    return [*kept, f"--junitxml={junit}", f"--failed-ids-out={rerun_failed}", f"--only-ids={failed}"]


def rerun_failures(step: Step, result: Result, reports: Path) -> Result:
    """Run a failed pytest step's failed tests once more; a test that passes now is reported as flaky.

    The step stays failed either way (docs/testing/README.md: zero flakes). Tests that fail again keep the reason of
    the rerun; flaky ones get FLAKY as their reason.
    """
    folder = reports / "rerun"
    failed = failed_tests(folder / f"{step.slug}.jsonl")
    if not failed or len(failed) > RERUN_LIMIT:
        return result
    rerun_failed, junit = folder / f"{step.slug}-rerun.jsonl", folder / f"{step.slug}-rerun.xml"
    rerun_failed.unlink(missing_ok=True)
    junit.unlink(missing_ok=True)
    started = time.monotonic()
    done = subprocess.run(
        rerun_command(step.command, folder / f"{step.slug}.jsonl", rerun_failed, junit),
        cwd=step.cwd or ROOT,
        env={**os.environ, **step.env},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    with (reports / "logs" / f"{step.slug}.log").open("a", encoding="utf-8") as log:
        log.write(f"\n--- rerun of the {len(failed)} failed test(s) (flaky check) ---\n{done.stdout or ''}")
    result.seconds += time.monotonic() - started
    if not junit.is_file():
        return result  # the rerun itself broke: keep the first run's failures
    still = {str(entry["nodeid"]) for entry in failed_tests(rerun_failed)}
    flaky = [entry for entry in failed if str(entry["nodeid"]) not in still]
    if flaky:
        result.failures = [
            Failure(",".join(entry.get("ids") or []) or "-", str(entry["location"]), FLAKY) for entry in flaky
        ] + read_junit(junit)[1]
    return result


def run_steps(steps: list[Step], reports: Path, tasks: dict[str, str]) -> list[Result]:
    """Run the steps in order (a failure does not stop the next one); pending steps are only listed."""
    results = []
    for step in steps:
        if step.task and tasks and tasks.get(step.task) != "done":
            results.append(Result(step, "pending"))
            continue
        print(f"  {step.name} ...", end=" ", flush=True)
        result = run_step(step, reports)
        if step.rerun and result.state == "failed":
            result = rerun_failures(step, result, reports)
        print(f"{result.state} ({result.seconds:.1f} s)", flush=True)
        results.append(result)
    return results


def exit_code(results: list[Result]) -> int:
    """1 when any step failed."""
    return 1 if any(result.state == "failed" for result in results) else 0


# --- summary ------------------------------------------------------------------------------------------------------


def render_summary(stage: str, results: list[Result], warnings: list[str], reports: Path) -> str:
    """reports/summary.md: header, warnings, one row per step, pending steps, traceability line, first failures."""
    commit, dirty = demo_tests.git_state()
    status = "FAIL" if exit_code(results) else "PASS"
    seconds = sum(result.seconds for result in results)
    when = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    head = [
        f"# verify {stage}: {status} | {when} | commit {commit}{' + local changes' if dirty else ''} | {seconds:.0f} s"
    ]
    head += [f"- {warning}" for warning in warnings]

    ran = [result for result in results if result.state != "pending"]
    rows = [
        f"| {r.step.name} | {r.state} | {r.counts.passed} | {r.counts.failed} | {r.counts.skipped} | {r.seconds:.1f} |"
        for r in ran
    ]
    pending = [f"{r.step.name} ({r.step.task})" for r in results if r.state == "pending"]
    tail = [f"Pending (tool arrives with its task): {', '.join(pending)}"] if pending else []
    tail += [line for r in ran for line in r.output.splitlines() if line.startswith("traceability:")][:1]

    failures = [failure for result in ran for failure in result.failures]
    listed = [f"{f.case} | {f.location} | {f.reason}" for f in failures[:LISTED_FAILURES]]
    if len(failures) > LISTED_FAILURES:
        listed.append(f"... and {len(failures) - LISTED_FAILURES} more: reports/logs/, reports/junit/")
    bottom = ["", "## First failures (ID | file:line | reason)", *listed] if listed else ["", "No failures."]

    table_head = ["", "| Step | Result | Passed | Failed | Skipped | Seconds |", "|---|---|---|---|---|---|"]
    room = SUMMARY_LINES - len(head) - len(table_head) - len(tail) - len(bottom)
    if len(rows) > room:
        rows = [
            *rows[: max(room - 1, 0)],
            f"| ... {len(rows) - max(room - 1, 0)} more steps in reports/junit/ | | | | | |",
        ]
    lines = [*head, *table_head, *rows, *tail, *bottom]
    return "\n".join(lines[:SUMMARY_LINES]) + "\n"


# --- stages -------------------------------------------------------------------------------------------------------


def db_port(root: Path = ROOT) -> str:
    """The host port of compose.yml's db service: DB_PORT from the environment or .env, else 5432."""
    if port := os.environ.get("DB_PORT"):
        return port
    env_file = root / ".env"
    lines = env_file.read_text(encoding="utf-8").splitlines() if env_file.is_file() else []
    values = [line.split("=", 1)[1].strip().strip("\"'") for line in lines if line.strip().startswith("DB_PORT=")]
    return values[-1] if values and values[-1] else "5432"


def database_for_full(
    *, docker_ready: bool, root: Path = ROOT, environment: Mapping[str, str] | None = None
) -> Database:
    """The full stage's database.

    TEST_DATABASE_URL in ``environment`` wins when it is set: CI runs PostgreSQL as a job service, and an empty value
    asks for SQLite. Otherwise PostgreSQL when Docker can run the compose db service, else SQLite with a warning.
    ``environment`` is None in tests, so the TEST_DATABASE_URL that verify hands to pytest cannot change the answer.
    """
    if environment is not None and "TEST_DATABASE_URL" in environment:
        url = environment["TEST_DATABASE_URL"]
        warning = None if url else "backend tests ran on SQLite: TEST_DATABASE_URL is empty"
        return Database(url, warning, from_environment=True)
    if docker_ready:
        return Database(POSTGRES_URL.format(port=db_port(root)), None)
    return Database("", "backend tests ran on SQLite: Docker is not available, so PostgreSQL-only tests were skipped")


def _docker_ready() -> bool:
    docker = shutil.which("docker")
    if docker is None:
        return False
    return subprocess.run([docker, "info"], capture_output=True, check=False).returncode == 0


@dataclass
class E2eStacks:
    """The two stacks the e2e stage needs: Newman's at base_url and Selenium's (mail sink) at selenium_url.

    Newman also confirms an email address at selenium_url (PM-AUTH-004).

    Stacks that already answer are used as they are. Otherwise compose.test.yml when Docker runs, else throw-away local
    APIs (SQLite, fake AI). Only what this object started is stopped.
    """

    context: Context
    processes: list[subprocess.Popen[bytes]] = field(default_factory=list)
    compose: bool = False

    def start(self, *, docker_ready: bool) -> list[str]:
        """Bring up what is missing; return the warning lines for the summary."""
        urls = {self.context.base_url: False, self.context.selenium_url: True}  # url -> needs the mail sink
        missing = {url: mail for url, mail in urls.items() if not demo_tests.healthy(url)}
        if not missing:
            return []
        if docker_ready and self._compose("up", "-d", "--wait", "--build"):
            self.compose = True
            return ["warning: e2e ran on compose.test.yml (PostgreSQL, the app image, fake AI)"]
        # REG-024: say why the local APIs were used; a compose stack that failed to start is not "no Docker".
        reason = "compose.test.yml failed to start; see the verify output" if docker_ready else "Docker not available"
        for url, mail in missing.items():
            process = demo_tests.start_local_stack(url, mail=mail)
            if process is not None:
                self.processes.append(process)
        return [f"warning: e2e ran against throw-away local APIs at {', '.join(missing)} ({reason})"]

    def stop(self) -> None:
        """Stop what start() started."""
        for process in self.processes:
            process.terminate()
            process.wait(timeout=30)
        if self.compose:
            # Kept before the stack goes away: the only record of what the API said when a suite failed.
            log = self.context.reports / "logs" / "compose.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            docker = shutil.which("docker") or "docker"
            logs = [docker, "compose", "-f", "compose.test.yml", "logs", "--no-color"]
            with log.open("w", encoding="utf-8") as output:
                subprocess.run(logs, cwd=self.context.root, stdout=output, stderr=subprocess.STDOUT, check=False)
            self._compose("down", "-v")

    def _compose(self, *arguments: str) -> bool:
        docker = shutil.which("docker") or "docker"
        command = [docker, "compose", "-f", "compose.test.yml", *arguments]
        return subprocess.run(command, cwd=self.context.root, check=False).returncode == 0


def _start_postgres(root: Path) -> bool:
    """Start the compose db service and create the test database; False when that fails."""
    docker = shutil.which("docker") or "docker"
    up = subprocess.run([docker, "compose", "up", "-d", "--wait", "db"], cwd=root, capture_output=True, check=False)
    if up.returncode != 0:
        return False
    create = [docker, "compose", "exec", "-T", "db", "psql", "-U", "adbanao", "-d", "postgres", "-c",
              "create database adbanao_test"]  # fmt: skip
    subprocess.run(create, cwd=root, capture_output=True, check=False)
    return True


def _in_git(folder: Path) -> bool:
    git = shutil.which("git")
    if git is None:
        return False
    done = subprocess.run([git, "rev-parse", "--is-inside-work-tree"], cwd=folder, capture_output=True, check=False)
    return done.returncode == 0


def _tool(name: str) -> str:
    """A console script installed next to this Python (lint-imports), else the bare name."""
    folder = Path(sys.executable).parent
    for candidate in (folder / name, folder / f"{name}.exe"):
        if candidate.is_file():
            return str(candidate)
    return name


def static_steps(context: Context) -> list[Step]:
    """Format, lint, types, import contracts, `TODO` tags and the generated docs for Python and the web app."""
    python = sys.executable
    web = context.web
    return [
        Step("ruff format", [python, "-m", "ruff", "format", "--check", "backend", "scripts"], "LINT-PY-001"),
        Step(
            "ruff check",
            [python, "-m", "ruff", "check", "--output-format", "concise", "backend", "scripts"],
            "LINT-PY-002",
        ),
        Step("mypy", [python, "-m", "mypy"], "LINT-PY-003"),
        Step("import contracts", [_tool("lint-imports")], "LINT-PY-004", env={"PYTHONPATH": "backend"}),
        Step("todo tags", [python, "scripts/check_todos.py"], "LINT-ALL-007"),
        Step("data model document", [python, "scripts/erd.py", "--check"]),
        Step("web typecheck", ["npx", "--no-install", "tsc", "--noEmit", "--pretty", "false"], "LINT-WEB-008", cwd=web),
        Step(
            "web lint",
            ["npx", "--no-install", "oxlint", "--deny-warnings", "--format", "unix", "src"],
            "LINT-WEB-009",
            cwd=web,
        ),
        Step(
            "web eslint",
            ["npx", "--no-install", "eslint", "--max-warnings", "0", "--format", "./eslint-lines.js", "src"],
            "LINT-WEB-009",
            cwd=web,
        ),
        Step("web format", ["npx", "--no-install", "prettier", "--check", "src"], "LINT-WEB-010", cwd=web),
    ]


def _vitest(context: Context, name: str, *options: str) -> Step:
    junit = context.reports / "junit" / f"{Step(name, []).slug}.xml"
    command = ["npx", "--no-install", "vitest", "run", *options, "--reporter=default", "--reporter=junit",
               f"--outputFile.junit={junit}"]  # fmt: skip
    return Step(name, command, cwd=context.web, junit=junit)


def _pytest(
    context: Context, name: str, *options: str, env: dict[str, str] | None = None, case: str | None = None
) -> Step:
    junit = context.reports / "junit" / f"{Step(name, []).slug}.xml"
    failed_ids = context.reports / "rerun" / f"{Step(name, []).slug}.jsonl"
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "junit_family=xunit1",
               f"--junitxml={junit}", f"--failed-ids-out={failed_ids}", *options]  # fmt: skip
    return Step(name, command, case or "-", env=env or {}, junit=junit, ok_codes=frozenset({0, 5}), rerun=True)


def _fuzz(context: Context, case: str, env: dict[str, str] | None = None) -> Step:
    """Schemathesis over every operation, in-process (backend/tests/api/test_api_fuzz.py)."""
    return _pytest(context, "schemathesis", "-m", "fuzz", "backend/tests/api/test_api_fuzz.py", env=env, case=case)


def stage_steps(stage: str, context: Context) -> list[Step]:
    """The steps of a stage, in order (docs/testing/README.md section 5)."""
    python = sys.executable
    reports = context.reports
    if stage == "fast":
        changed = ["--changed", "--passWithNoTests"] if _in_git(context.web) else ["--passWithNoTests"]
        return [
            *static_steps(context),
            _pytest(
                context,
                "unit tests (affected)",
                "--testmon",
                "-m",
                "not fuzz",  # the fuzz run takes ~20 s; the full stage runs it
                "backend/tests",
                env={"TESTMON_DATAFILE": str(reports / ".testmondata")},
            ),
            _vitest(context, "web tests (changed)", *changed),
        ]
    if stage == "full":
        database = {"TEST_DATABASE_URL": context.database_url} if context.database_url else {}
        return [
            *static_steps(context),
            _pytest(
                context,
                "backend tests",
                "-m",
                "not fuzz",  # its own step below
                "backend/tests",
                "--cov",
                "--cov-report=html:reports/coverage",
                "--cov-report=xml:reports/coverage.xml",  # the evidence site's coverage badge
                "--cov-report=term:skip-covered",
                env=database,
            ),
            Step("backend coverage", [python, "scripts/check_coverage.py"]),
            _vitest(context, "web tests", "--coverage"),
            _fuzz(context, "API-FUZZ-001", env=database),
            *[
                step
                for step in security_steps(context)
                if step.name in {"exceptions", "semgrep", "pip-audit", "npm audit"}
            ],
            Step("traceability", [python, "scripts/traceability.py"], "LINT-ALL-018"),
        ]
    if stage == "e2e":
        newman_urls = ["--env-var", f"base_url={context.base_url}", "--env-var", f"mail_url={context.selenium_url}"]
        axe = context.web / "node_modules" / "axe-core" / "axe.min.js"
        selenium = ["tests/e2e", "--base-url", context.selenium_url, "--alluredir", "reports/allure-results",
                    "--a11y-gate", "--axe-js", str(axe)]  # fmt: skip
        return [
            Step(
                "newman",
                ["npm", "run", "-s", "test:api", "--", *newman_urls],
                cwd=context.web,
                junit=reports / "newman" / "junit.xml",
            ),
            _pytest(context, "selenium", *selenium, "--clean-alluredir"),
            _pytest(context, "selenium mobile", *selenium, "--device", "mobile"),
            # The API scripts CI ran inline before P1-09; last, so the users they create cannot disturb the suites.
            Step("smoke test", [python, "scripts/smoke_test.py", context.base_url]),
            Step("demo users", [python, "scripts/seed_demo.py", context.base_url]),
            Step("demo users again", [python, "scripts/seed_demo.py", context.base_url]),  # seeding must repeat
            Step("admin checks", [python, "scripts/e2e_admin.py", context.base_url]),
        ]
    if stage == "security":
        return security_steps(context)
    if stage == "evidence":
        return [*stage_steps("full", context), *stage_steps("e2e", context),
                Step("evidence site", [python, "scripts/evidence_site.py"], "LINT-ALL-020", task="P1-18")]  # fmt: skip
    raise ValueError(f"unknown stage {stage!r}")


def security_steps(context: Context) -> list[Step]:
    """SEC-SCAN-001..010 (docs/testing/security.md); scripts/security_gate.py applies the gates and the exceptions."""
    python = sys.executable

    def gate(name: str, scanner: str, case: str, *options: str) -> Step:
        return Step(name, [python, "scripts/security_gate.py", scanner, *options], case)

    return [
        Step(
            "ruff security rules",
            [python, "-m", "ruff", "check", "--select", "S", "--output-format", "concise", "backend", "scripts"],
            "SEC-SCAN-001",
        ),
        gate("exceptions", "exceptions", "SEC-SCAN-003"),
        gate("semgrep", "semgrep", "SEC-SCAN-002"),
        gate("pip-audit", "pip-audit", "SEC-SCAN-003"),
        gate("osv-scanner", "osv", "SEC-SCAN-003"),
        Step("npm audit", ["npm", "audit", "--omit=dev", "--audit-level=moderate"], "SEC-SCAN-004", cwd=context.web),
        gate("gitleaks", "gitleaks", "SEC-SCAN-005"),
        gate("trivy", "trivy", "SEC-SCAN-006"),
        # Right after trivy, which has just built the image: a provider call from inside it (P1-22).
        Step("image calls providers", [python, "scripts/check_image.py"], "REG-018"),
        gate("zap baseline", "zap-baseline", "SEC-SCAN-007", "--base-url", context.base_url),
        gate("zap api scan", "zap-api", "SEC-SCAN-008", "--base-url", context.base_url),
        _fuzz(context, "SEC-SCAN-009"),
        gate("hadolint", "hadolint", "SEC-SCAN-010"),
    ]


# --- main ---------------------------------------------------------------------------------------------------------


def parse_arguments(argv: list[str]) -> tuple[argparse.Namespace, list[str]]:
    """The stage and options; unknown options go on to scripts/demo_tests.py in the demo stage."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("stage", choices=STAGES)
    parser.add_argument("--list", action="store_true", help="print the stage's steps and exit")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Newman's stack (started if down)")
    parser.add_argument(
        "--selenium-url", default="http://localhost:8001", help="Selenium's stack, with the mail sink (started if down)"
    )
    parser.add_argument("--web", type=Path, default=ROOT / "web", help="the web app folder")
    parser.add_argument("--tasks", type=Path, default=ROOT / "docs" / "agent" / "TASKS.md")
    parser.add_argument(
        "--only", action="append", default=[], metavar="PREFIX", help="run only steps whose name starts with this"
    )
    parser.add_argument(
        "--skip", action="append", default=[], metavar="PREFIX", help="leave out steps whose name starts with this"
    )
    return parser.parse_known_args(argv)


def select_steps(steps: list[Step], only: list[str], skip: list[str]) -> list[Step]:
    """The steps --only and --skip keep (CI runs ZAP in its own job: `--skip zap` there and `--only zap`)."""
    return [
        step
        for step in steps
        if (not only or step.name.startswith(tuple(only))) and not step.name.startswith(tuple(skip))
    ]


def main(argv: list[str] | None = None) -> int:
    """Run a stage and write reports/summary.md; return the exit code."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    arguments, rest = parse_arguments(sys.argv[1:] if argv is None else argv)
    if arguments.stage == "demo":
        return subprocess.call([sys.executable, str(ROOT / "scripts" / "demo_tests.py"), *rest], cwd=ROOT)
    context = Context(
        web=arguments.web.resolve(),
        base_url=arguments.base_url.rstrip("/"),
        selenium_url=arguments.selenium_url.rstrip("/"),
    )
    tasks = read_tasks(arguments.tasks)
    steps = select_steps(stage_steps(arguments.stage, context), arguments.only, arguments.skip)
    if arguments.list:
        for step in steps:
            pending = step.task and tasks and tasks.get(step.task) != "done"
            print(f"{step.name}\t{'pending ' + str(step.task) if pending else 'runs'}\t{' '.join(step.command)}")
        return 0

    warnings = []
    if arguments.stage in {"full", "evidence"}:
        database = database_for_full(docker_ready=_docker_ready(), environment=os.environ)
        if database.url and not database.from_environment and not _start_postgres(ROOT):
            database = Database("", "backend tests ran on SQLite: `docker compose up db` failed")
        context.database_url = database.url
        if database.warning:
            warnings.append(f"warning: {database.warning}")
    stacks = E2eStacks(context)
    needs_stack = arguments.stage in {"e2e", "evidence"} or any(step.name.startswith("zap") for step in steps)
    if needs_stack:  # the suites and ZAP use the running stacks
        warnings.extend(stacks.start(docker_ready=_docker_ready()))

    print(f"verify {arguments.stage}")
    context.reports.mkdir(parents=True, exist_ok=True)
    try:
        results = run_steps(steps, context.reports, tasks)
    finally:
        stacks.stop()
    summary = render_summary(arguments.stage, results, warnings, context.reports)
    (context.reports / "summary.md").write_text(summary, encoding="utf-8")
    print(summary)
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main())
