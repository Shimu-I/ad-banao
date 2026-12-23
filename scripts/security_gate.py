#!/usr/bin/env python3
"""Run one security scanner (SEC-SCAN-002..010) and apply its gate and the accepted exceptions.

    python scripts/security_gate.py semgrep
    python scripts/security_gate.py pip-audit | osv | gitleaks | hadolint | trivy | exceptions
    python scripts/security_gate.py zap-baseline --base-url http://localhost:8000
    python scripts/security_gate.py zap-api --base-url http://localhost:8000

Each scanner writes its full report (and SARIF where the tool makes one) to reports/security/, then this script keeps
the findings the gate counts (docs/testing/security.md), drops the ones an unexpired exception covers, and prints one
line per remaining finding as `CASE | location | reason`, the form scripts/verify.py reads. The exit code is 1 when
anything remains, when an exception has expired, or when an exception no longer matches any finding (the table may
only shrink).

Exceptions live in the "Accepted exceptions" table of docs/testing/security.md. The Finding cell starts with a key in
backticks: `<scanner>:<ids>@<where>`, where ids is a comma-separated list of rule or advisory IDs and where is a path,
package or URL prefix (`*` for any). Scanners: semgrep (last part of the rule id, path), dep (advisory id or alias,
package; pip-audit and osv-scanner), trivy (CVE, package), zap (alert plugin id, URL prefix).

Binaries come from .tools/bin (scripts/install_security_tools.sh) or PATH; Semgrep and pip-audit from the Python
environment running this script. Trivy and ZAP need Docker.
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports" / "security"
CATALOGUE = ROOT / "docs" / "testing" / "security.md"
IMAGE = "adbanao-test"  # the compose.test.yml image, built from backend/Dockerfile
ZAP_IMAGE = "ghcr.io/zaproxy/zaproxy:stable"
SEMGREP_PACKS = ["p/python", "p/fastapi", "p/typescript", "p/react", "p/secrets", "p/owasp-top-ten"]
LOCKFILES = ["backend/requirements.txt", "backend/requirements-dev.txt", "web/package-lock.json"]
EXCEPTION_ROW = re.compile(
    r"^\|\s*(SEC-SCAN-\d{3})\s*\|\s*`([a-z-]+):([^@`]+)@([^`]+)`[^|]*\|([^|]*)\|\s*([^|]*?)\s*\|([^|]*)\|"
)
ZAP_HIGH, ZAP_MEDIUM = 3, 2
# Left out of the signed-in API scan: they end its session. Sign-out and password change are tested by the API suite.
SESSION_ENDING = {"/api/v1/auth/logout", "/api/v1/users/me/password", "/api/v1/admin/users/{user_id}/sign-out"}
TEST_PASSWORD = f"Zap-{secrets.token_urlsafe(12)}-9"  # a throw-away account on the test stack; never reused


@dataclass(frozen=True)
class Finding:
    """One finding a gate counts."""

    case: str
    scanner: str
    ids: frozenset[str]  # the rule or advisory IDs and aliases it can be excepted by
    where: str  # path, package or URL
    location: str
    reason: str


@dataclass
class AcceptedException:
    """One row of the accepted-exceptions table."""

    case: str
    scanner: str
    ids: frozenset[str]
    where: str
    expires: str
    line: int
    used: bool = False

    def covers(self, finding: Finding) -> bool:
        """Whether this row excepts the finding."""
        place = self.where in {"*", finding.where} or finding.where.startswith(self.where)
        return finding.scanner == self.scanner and bool(self.ids & finding.ids) and place


class GateError(Exception):
    """The scanner could not run (missing tool, no Docker, bad output)."""


# --- the exceptions table ----------------------------------------------------------------------------------------


def read_exceptions(path: Path = CATALOGUE) -> list[AcceptedException]:
    """Rows of the accepted-exceptions table."""
    rows = []
    in_table = False
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.startswith("## "):
            in_table = line.strip() == "## Accepted exceptions"
            continue
        if in_table and (match := EXCEPTION_ROW.match(line)):
            case, scanner, ids, where, _reason, expires, _approved = match.groups()
            rows.append(
                AcceptedException(
                    case=case,
                    scanner=scanner,
                    ids=frozenset(part.strip() for part in ids.split(",")),
                    where=where.strip(),
                    expires=expires,
                    line=number,
                )
            )
    return rows


def malformed_exceptions(path: Path = CATALOGUE) -> list[str]:
    """Table rows that do not parse, have no valid date or name no approver."""
    problems = []
    in_table = False
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.startswith("## "):
            in_table = line.strip() == "## Accepted exceptions"
            continue
        if not in_table or not line.startswith("| SEC-"):
            continue
        match = EXCEPTION_ROW.match(line)
        if not match:
            problems.append(
                f"- | {path.name}:{number} | exception row does not parse (see the key format above the table)"
            )
            continue
        try:
            dt.date.fromisoformat(match.group(6))
        except ValueError:
            problems.append(f"- | {path.name}:{number} | Expires is not a date (YYYY-MM-DD)")
        if not match.group(7).strip():
            problems.append(f"- | {path.name}:{number} | Approved by is empty")
    return problems


def apply_exceptions(
    findings: list[Finding], scanner: str, case: str, today: dt.date | None = None
) -> tuple[list[Finding], list[str]]:
    """Findings left after the exceptions, and the problems with this scan's rows (same scanner key and case)."""
    today = today or dt.datetime.now(dt.UTC).date()
    rows = [row for row in read_exceptions() if row.scanner == scanner and row.case == case]
    problems = []
    live = []
    for row in rows:
        if dt.date.fromisoformat(row.expires) < today:
            problems.append(f"{row.case} | {CATALOGUE.name}:{row.line} | exception expired on {row.expires}")
        else:
            live.append(row)
    left = []
    for finding in findings:
        covering = [row for row in live if row.covers(finding)]
        for row in covering:
            row.used = True
        if not covering:
            left.append(finding)
    problems += [
        f"{row.case} | {CATALOGUE.name}:{row.line} | exception matches no finding any more: delete the row"
        for row in live
        if not row.used
    ]
    return left, problems


# --- running tools ------------------------------------------------------------------------------------------------


def tool(name: str) -> str:
    """Path of a scanner: .tools/bin, then this Python's scripts folder, then PATH."""
    for folder in (ROOT / ".tools" / "bin", Path(sys.executable).parent):
        candidate = folder / name
        if candidate.is_file():
            return str(candidate)
    found = shutil.which(name)
    if not found:
        hint = (
            "pip install -r backend/requirements-dev.txt" if name in {"semgrep", "pip-audit"} else "make security-tools"
        )
        raise GateError(f"{name} is not installed ({hint})")
    return found


def run(
    command: list[str], ok: Iterable[int] = (0,), *, input: str | None = None, timeout: float | None = None
) -> subprocess.CompletedProcess[str]:
    """Run a command, raising GateError on an exit code outside ok.

    Args:
        command: The program and its arguments, run from the repo root.
        ok: Exit codes that count as success.
        input: Text sent to the command's standard input.
        timeout: Seconds before the command is stopped.
    """
    process = subprocess.run(
        command, cwd=ROOT, capture_output=True, text=True, check=False, input=input, timeout=timeout
    )
    if process.returncode not in set(ok):
        detail = (process.stderr or process.stdout).strip().splitlines()[-3:]
        raise GateError(f"{Path(command[0]).name} exited {process.returncode}: {' / '.join(detail)}")
    return process


def docker() -> str:
    """The docker command, when its daemon answers."""
    path = shutil.which("docker")
    if not path or subprocess.run([path, "info"], capture_output=True, check=False).returncode != 0:
        raise GateError("Docker is not available (start the daemon; Trivy and ZAP run in containers or on the image)")
    return path


def _load_report(path: Path) -> object:
    """The parsed JSON of a report the scanner wrote."""
    if not path.is_file():
        raise GateError(f"{path.relative_to(ROOT)} was not written")
    return json.loads(path.read_text(encoding="utf-8"))


def read_json(path: Path) -> dict[str, Any]:
    """A report the scanner wrote as one JSON object."""
    report = _load_report(path)
    if not isinstance(report, dict):
        raise GateError(f"{path.relative_to(ROOT)} is not a JSON object")
    return report


def read_json_list(path: Path) -> list[dict[str, Any]]:
    """A report the scanner wrote as a JSON array of objects (gitleaks)."""
    report = _load_report(path)
    if not isinstance(report, list) or not all(isinstance(item, dict) for item in report):
        raise GateError(f"{path.relative_to(ROOT)} is not a JSON array of objects")
    return report


# --- scanners -----------------------------------------------------------------------------------------------------


def semgrep(_: argparse.Namespace) -> list[Finding]:
    """SEC-SCAN-002: 0 high/medium (Semgrep ERROR/WARNING) in the repository."""
    configs = [part for pack in SEMGREP_PACKS for part in ("--config", pack)]
    sarif, report = REPORTS / "semgrep.sarif", REPORTS / "semgrep.json"
    run(
        [
            tool("semgrep"),
            "scan",
            "--metrics",
            "off",
            "--quiet",
            *configs,
            "--severity",
            "ERROR",
            "--severity",
            "WARNING",
            "--sarif-output",
            str(sarif),
            "--json-output",
            str(report),
        ],
    )
    return [
        Finding(
            "SEC-SCAN-002",
            "semgrep",
            frozenset({item["check_id"].rsplit(".", 1)[-1]}),
            item["path"],
            f"{item['path']}:{item['start']['line']}",
            f"{item['extra']['severity'].lower()} {item['check_id'].rsplit('.', 1)[-1]}",
        )
        for item in read_json(report)["results"]
    ]


def pip_audit(_: argparse.Namespace) -> list[Finding]:
    """SEC-SCAN-003: no known vulnerability in the runtime packages (backend/requirements.txt)."""
    report = REPORTS / "pip-audit.json"
    run(
        [
            tool("pip-audit"),
            "--require-hashes",
            "--disable-pip",
            "-r",
            "backend/requirements.txt",
            "--format",
            "json",
            "--output",
            str(report),
            "--progress-spinner",
            "off",
        ],
        ok=(0, 1),
    )
    return [
        Finding(
            "SEC-SCAN-003",
            "dep",
            frozenset({vuln["id"], *vuln.get("aliases", [])}),
            package["name"],
            f"backend/requirements.txt:{package['name']}=={package['version']}",
            f"{vuln['id']} (fix: {', '.join(vuln.get('fix_versions', [])) or 'none'})",
        )
        for package in read_json(report)["dependencies"]
        for vuln in package.get("vulns", [])
    ]


def osv(_: argparse.Namespace) -> list[Finding]:
    """SEC-SCAN-003: no known vulnerability in any lockfile (runtime and dev)."""
    report = REPORTS / "osv-scanner.json"
    lockfiles = [part for lockfile in LOCKFILES for part in ("-L", lockfile)]
    scan = [tool("osv-scanner"), "scan", "source", *lockfiles]
    run([*scan, "--format", "json", "--output-file", str(report)], ok=(0, 1))
    run([*scan, "--format", "sarif", "--output-file", str(REPORTS / "osv-scanner.sarif")], ok=(0, 1))
    findings = []
    for result in read_json(report).get("results", []):
        source = Path(result["source"]["path"]).resolve().relative_to(ROOT).as_posix()
        for package in result.get("packages", []):
            name, version = package["package"]["name"], package["package"]["version"]
            details = {vuln["id"]: vuln for vuln in package.get("vulnerabilities", [])}
            for group in package.get("groups", []):
                aliases = {alias for vuln_id in group["ids"] for alias in details.get(vuln_id, {}).get("aliases", [])}
                findings.append(
                    Finding(
                        "SEC-SCAN-003",
                        "dep",
                        frozenset({*group["ids"], *aliases}),
                        name,
                        f"{source}:{name}@{version}",
                        f"{group['ids'][0]} {details.get(group['ids'][0], {}).get('summary', '')}".strip(),
                    )
                )
    return findings


def gitleaks(_: argparse.Namespace) -> list[Finding]:
    """SEC-SCAN-005: no secret in the git history or in any file git tracks or would add."""
    binary = tool("gitleaks")
    history, tree = REPORTS / "gitleaks-history.json", REPORTS / "gitleaks-tree.json"
    common = ["--redact", "--no-banner", "--log-level", "error", "--exit-code", "0"]
    run([binary, "git", *common, "-f", "json", "-r", str(history), "."])
    run([binary, "git", *common, "-f", "sarif", "-r", str(REPORTS / "gitleaks.sarif"), "."])
    run([binary, "dir", *common, "-f", "json", "-r", str(tree), "."])
    leaks = read_json_list(history)
    in_tree = read_json_list(tree)
    files = sorted({leak["File"] for leak in in_tree})
    # The tree holds ignored folders (node_modules, virtual environments, reports); only files git would keep count.
    ignored = set(run(["git", "check-ignore", "--stdin"], ok=(0, 1), input="\n".join(files)).stdout.splitlines())
    leaks += [leak for leak in in_tree if leak["File"] not in ignored]
    return [
        Finding(
            "SEC-SCAN-005",
            "gitleaks",
            frozenset({leak["RuleID"]}),
            leak["File"],
            f"{leak['File']}:{leak['StartLine']}" + (f" ({leak['Commit'][:8]})" if leak.get("Commit") else ""),
            f"{leak['RuleID']} (value redacted)",
        )
        for leak in leaks
    ]


def hadolint(_: argparse.Namespace) -> list[Finding]:
    """SEC-SCAN-010: no Hadolint warning or error in backend/Dockerfile."""
    binary = tool("hadolint")
    sarif = run([binary, "-f", "sarif", "--no-fail", "backend/Dockerfile"]).stdout
    (REPORTS / "hadolint.sarif").write_text(sarif, encoding="utf-8")
    process = run([binary, "-f", "json", "--failure-threshold", "warning", "backend/Dockerfile"], ok=(0, 1))
    return [
        Finding(
            "SEC-SCAN-010",
            "hadolint",
            frozenset({item["code"]}),
            item["file"],
            f"{item['file']}:{item['line']}",
            f"{item['level']} {item['code']} {item['message']}",
        )
        for item in json.loads(process.stdout or "[]")
        if item["level"] in {"warning", "error"}
    ]


def staged_context(target: Path) -> Path:
    """Copy what backend/Dockerfile.dockerignore lets in (its `**` plus `!path` lines and exclusions) to target."""
    lines = [line.strip() for line in (ROOT / "backend" / "Dockerfile.dockerignore").read_text().splitlines()]
    rules = [line for line in lines if line and not line.startswith("#") and line != "**"]
    included = [line[1:] for line in rules if line.startswith("!")]
    excluded = [line for line in rules if not line.startswith("!")]

    def skip(folder: str, names: list[str]) -> set[str]:
        relative = Path(folder).relative_to(ROOT)
        return {name for name in names if any(fnmatch.fnmatch((relative / name).as_posix(), rule) for rule in excluded)}

    for path in included:
        source, destination = ROOT / path, target / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, destination, ignore=skip)
        elif source.is_file():
            shutil.copy2(source, destination)
    (target / "backend").mkdir(exist_ok=True)
    shutil.copy2(ROOT / "backend" / "Dockerfile", target / "backend" / "Dockerfile")
    return target


def build_image(command: str) -> None:
    """Build the image from backend/Dockerfile, as compose.test.yml and CI do."""
    if subprocess.run([command, "buildx", "version"], capture_output=True, check=False).returncode == 0:
        run([command, "build", "-f", "backend/Dockerfile", "-t", IMAGE, "."], timeout=1800)
        return
    # The legacy builder ignores backend/Dockerfile.dockerignore and would copy local node_modules and virtual
    # environments into the image, so it gets a folder holding only what that file lets in.
    with tempfile.TemporaryDirectory() as folder:
        context = staged_context(Path(folder))
        run([command, "build", "-f", "backend/Dockerfile", "-t", IMAGE, str(context)], timeout=1800)


def trivy(arguments: argparse.Namespace) -> list[Finding]:
    """SEC-SCAN-006: no fixable high/critical vulnerability in the image built from backend/Dockerfile."""
    command = docker()
    binary = tool("trivy")
    if not arguments.no_build:
        build_image(command)
    report = REPORTS / "trivy.json"
    run(
        [
            binary,
            "image",
            "--quiet",
            "--severity",
            "HIGH,CRITICAL",
            "--ignore-unfixed",
            "--format",
            "json",
            "--output",
            str(report),
            IMAGE,
        ],
        timeout=1800,
    )
    run([binary, "convert", "--format", "sarif", "--output", str(REPORTS / "trivy.sarif"), str(report)])
    return [
        Finding(
            "SEC-SCAN-006",
            "trivy",
            frozenset({vuln["VulnerabilityID"]}),
            vuln["PkgName"],
            f"{IMAGE}:{result['Target']}:{vuln['PkgName']}@{vuln['InstalledVersion']}",
            f"{vuln['Severity'].lower()} {vuln['VulnerabilityID']} (fix: {vuln.get('FixedVersion', '')})",
        )
        for result in read_json(report).get("Results", [])
        for vuln in result.get("Vulnerabilities") or []
    ]


def _zap(arguments: argparse.Namespace, script: str, case: str, options: Callable[[str], list[str]]) -> list[Finding]:
    """Run a ZAP packaged scan in its container against the stack and keep the high and medium alerts."""
    command = docker()
    target = arguments.base_url.rstrip("/")
    network = ["--network", "host"]
    if sys.platform != "linux":  # Docker Desktop: the host is reached by name, not through the host network
        target = re.sub(r"//(localhost|127\.0\.0\.1)", "//host.docker.internal", target)
        network = []
    name = script.removesuffix(".py")
    # ZAP runs as its own user (uid 1000) so it can write its home folder; that user needs to write the reports folder.
    # Running it as the CI runner's uid, as before, made it stop with "Failed to start ZAP".
    REPORTS.mkdir(parents=True, exist_ok=True)
    REPORTS.chmod(0o777)
    mount = ["-v", f"{REPORTS}:/zap/wrk:rw"]
    run(
        [
            command,
            "run",
            "--rm",
            *network,
            *mount,
            ZAP_IMAGE,
            script,
            *options(target),
            "-J",
            f"{name}.json",
            "-r",
            f"{name}.html",
            "-I",
        ],
        ok=(0, 1, 2),
        timeout=3600,
    )
    findings = []
    for site in read_json(REPORTS / f"{name}.json").get("site", []):
        for alert in site.get("alerts", []):
            if int(alert["riskcode"]) < ZAP_MEDIUM:
                continue
            for instance in alert.get("instances", [])[:1] or [{"uri": site.get("@name", target)}]:
                findings.append(
                    Finding(
                        case,
                        "zap",
                        frozenset({str(alert["pluginid"])}),
                        instance["uri"],
                        instance["uri"],
                        f"{risk(alert)} {alert['pluginid']} {alert['name']}",
                    )
                )
    return findings


def risk(alert: dict[str, Any]) -> str:
    """ZAP's risk code as a word."""
    return "high" if int(alert["riskcode"]) >= ZAP_HIGH else "medium"


def zap_baseline(arguments: argparse.Namespace) -> list[Finding]:
    """SEC-SCAN-007: spider and passive scan of the running app; 0 high, 0 unaccepted medium."""
    return _zap(arguments, "zap-baseline.py", "SEC-SCAN-007", lambda target: ["-t", f"{target}/"])


def session_cookie(base_url: str) -> str:
    """Sign up a throw-away seller on the test stack and return its session cookie (the ZAP auth script)."""
    email = f"zap+{dt.datetime.now(dt.UTC).strftime('%Y%m%d%H%M%S%f')}@adbanao.test"
    body = {"email": email, "password": TEST_PASSWORD, "display_name": "ZAP Scanner"}
    response = httpx.post(f"{base_url.rstrip('/')}/api/v1/auth/signup", json=body, timeout=30)
    if response.status_code != httpx.codes.CREATED:
        raise GateError(f"sign-up for the ZAP API scan failed: {response.status_code}")
    return str(response.cookies["adbanao_session"])


def zap_api(arguments: argparse.Namespace) -> list[Finding]:
    """SEC-SCAN-008: active scan of every OpenAPI operation, signed in; 0 high, 0 unaccepted medium."""
    cookie = session_cookie(arguments.base_url)
    # ZAP's replacer adds the session cookie to every request, so the scan reaches the routes behind sign-in.
    replacer = " ".join(
        f"-config replacer.full_list(0).{key}={value}"
        for key, value in {
            "description": "session",
            "enabled": "true",
            "matchtype": "REQ_HEADER",
            "matchstr": "Cookie",
            "regex": "false",
            "replacement": f"adbanao_session={cookie}",
        }.items()
    )
    # Operations that end or change the scanner's own session would turn the rest of the scan into anonymous 401s
    # (ZAP's API import ignores its global exclude list), so ZAP gets the OpenAPI document without them.
    document = httpx.get(f"{arguments.base_url.rstrip('/')}/openapi.json", timeout=30).json()
    document["paths"] = {path: item for path, item in document["paths"].items() if path not in SESSION_ENDING}
    (REPORTS / "zap-openapi.json").write_text(json.dumps(document), encoding="utf-8")
    return _zap(
        arguments,
        "zap-api-scan.py",
        "SEC-SCAN-008",
        lambda target: ["-t", "/zap/wrk/zap-openapi.json", "-f", "openapi", "-O", target, "-z", replacer],
    )


def exceptions(_: argparse.Namespace) -> list[Finding]:
    """The table itself: every row parses, has a date and an approver, and none has expired."""
    today = dt.datetime.now(dt.UTC).date()
    for problem in malformed_exceptions():
        print(problem)
    expired = [row for row in read_exceptions() if dt.date.fromisoformat(row.expires) < today]
    for row in expired:
        print(f"{row.case} | {CATALOGUE.name}:{row.line} | exception expired on {row.expires}")
    if malformed_exceptions() or expired:
        raise SystemExit(1)
    return []


SCANNERS: dict[str, tuple[str, str, Callable[[argparse.Namespace], list[Finding]]]] = {
    "semgrep": ("semgrep", "SEC-SCAN-002", semgrep),
    "pip-audit": ("dep", "SEC-SCAN-003", pip_audit),
    "osv": ("dep", "SEC-SCAN-003", osv),
    "gitleaks": ("gitleaks", "SEC-SCAN-005", gitleaks),
    "hadolint": ("hadolint", "SEC-SCAN-010", hadolint),
    "trivy": ("trivy", "SEC-SCAN-006", trivy),
    "zap-baseline": ("zap", "SEC-SCAN-007", zap_baseline),
    "zap-api": ("zap", "SEC-SCAN-008", zap_api),
    "exceptions": ("-", "-", exceptions),
}


def main(argv: list[str] | None = None) -> int:
    """Run the scanner, print what the gate counts, return 1 if anything does."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("scanner", choices=sorted(SCANNERS))
    parser.add_argument("--base-url", default="http://localhost:8000", help="the running stack ZAP scans")
    parser.add_argument("--no-build", action="store_true", help="trivy: scan the existing image, do not rebuild it")
    arguments = parser.parse_args(argv)
    REPORTS.mkdir(parents=True, exist_ok=True)
    key, case, scan = SCANNERS[arguments.scanner]
    try:
        findings = scan(arguments)
    except GateError as error:
        print(f"- | {arguments.scanner} | {error}")
        return 1
    if key == "-":
        print("exceptions table: ok")
        return 0
    left, problems = apply_exceptions(findings, key, case)
    if arguments.scanner == "pip-audit":
        # pip-audit and osv-scanner share the dep rows; only osv-scanner (all lockfiles) judges unused ones.
        problems = [problem for problem in problems if "matches no finding" not in problem]
    for finding in left:
        print(f"{finding.case} | {finding.location} | {finding.reason}")
    for problem in problems:
        print(problem)
    excepted = len(findings) - len(left)
    print(f"{arguments.scanner}: {len(findings)} findings, {excepted} under accepted exceptions, {len(left)} counted")
    return 1 if left or problems else 0


if __name__ == "__main__":
    sys.exit(main())
