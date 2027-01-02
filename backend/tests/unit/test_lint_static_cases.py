"""Static gates: LINT-PY-005, LINT-DEP-017, LINT-DOC-016 (lint-static.md); SEC-DEP-001, SEC-SSRF-001 (security.md)."""

import ast
import importlib.util
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.parse import urlparse

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
APP = ROOT / "backend" / "app"
BARE_BROAD_EXCEPT = re.compile(r"except Exception:\s*$|except:\s*$")
ALLOWED_HOSTS = {
    "generativelanguage.googleapis.com",  # Gemini text and photo check
    "api.groq.com",
    "openrouter.ai",  # free models for ad text
    "api.cloudflare.com",  # FLUX backgrounds
    "api.mailjet.com",
    "api.brevo.com",
    "script.google.com",  # the Gmail Apps Script that sends sign-up codes
    "localhost",  # the default frontend origin in development
}
HTTP_CALLS = {"post", "get", "put", "patch", "delete", "request", "stream", "urlopen", "_post_json"}


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look their module up here
    spec.loader.exec_module(module)
    return module


def _ruff_lint() -> dict:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["ruff"]["lint"]


# ------------------------------------------------------------------------------------------------ LINT-PY-005


@pytest.mark.tc("LINT-PY-005")
def test_ruff_checks_for_blind_excepts():
    assert "BLE" in _ruff_lint()["select"]


@pytest.mark.tc("LINT-PY-005")
def test_every_broad_except_is_on_the_tagged_allow_list():
    allowed = [
        pattern for pattern, rules in _ruff_lint()["per-file-ignores"].items() if "BLE001" in rules
    ]  # their task tags are checked by LINT-PY-002
    outside = []
    for path in APP.rglob("*.py"):
        relative = path.relative_to(ROOT).as_posix()
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if BARE_BROAD_EXCEPT.search(line) and not any(_matches(relative, pattern) for pattern in allowed):
                outside.append(f"{relative}:{number}")
    assert outside == []


def _matches(path: str, pattern: str) -> bool:
    braces = re.search(r"\{([^}]*)\}", pattern)
    patterns = [pattern.replace(braces.group(0), part) for part in braces.group(1).split(",")] if braces else [pattern]
    return any(Path(path).match(candidate) for candidate in patterns)


# ------------------------------------------------------------------------------------------------ LINT-DEP-017


@pytest.mark.tc("LINT-DEP-017")
def test_every_dependency_licence_is_allowed_or_reviewed(capsys):
    licences = _load("check_licences", ROOT / "scripts" / "check_licences.py")

    assert licences.main([]) == 0, capsys.readouterr().out


@pytest.mark.tc("LINT-DEP-017")
@pytest.mark.parametrize(
    ("licence", "expected"),
    [
        ("MIT", "allowed"),
        ("BSD-3-Clause OR GPL-2.0", "allowed"),
        ("Apache-2.0 AND CNRI-Python", "allowed"),
        ("OFL-1.1", "allowed"),
        ("GPL-3.0-only", "disallowed"),
        ("AGPL-3.0", "disallowed"),
        ("CC-BY-NC-4.0", "disallowed"),
        ("LGPL-3.0-only", "review"),
        ("", "review"),
    ],
)
def test_licence_verdicts(licence, expected):
    licences = _load("check_licences", ROOT / "scripts" / "check_licences.py")

    assert licences.verdict(licence) == expected


# ------------------------------------------------------------------------------------------------ LINT-DOC-016


def _docker_runs() -> bool:
    if not shutil.which("docker"):
        return False
    return subprocess.run(["docker", "info"], capture_output=True, check=False).returncode == 0


@pytest.mark.tc("LINT-DOC-016")
def test_docs_have_no_broken_links():
    if not _docker_runs():
        pytest.skip("lychee runs in Docker, which is not running here; CI and make verify with Docker run it")
    version = re.search(r"^LYCHEE_VERSION\s*[:?]?=\s*(\S+)", (ROOT / "Makefile").read_text(encoding="utf-8"), re.M)
    assert version, "LYCHEE_VERSION is not set in the Makefile"
    result = subprocess.run(
        [
            "docker", "run", "--rm", "-v", f"{ROOT}:/input", "-w", "/input",
            f"lycheeverse/lychee:{version.group(1)}", "--config", "lychee.toml", "./**/*.md",
        ],
        capture_output=True, text=True, encoding="utf-8", check=False, timeout=600,
    )  # fmt: skip
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-1000:]


# ------------------------------------------------------------------------------------------------ SEC-DEP-001

PIN = re.compile(r"^[A-Za-z0-9_.\-]+==")


@pytest.mark.tc("SEC-DEP-001")
@pytest.mark.parametrize("lock", ["requirements.txt", "requirements-dev.txt"])
def test_every_python_pin_carries_hashes(lock):
    lines = (ROOT / "backend" / lock).read_text(encoding="utf-8").splitlines()
    unhashed = [
        line.split("==")[0]
        for index, line in enumerate(lines)
        if PIN.match(line) and not (index + 1 < len(lines) and lines[index + 1].strip().startswith("--hash=sha256:"))
    ]

    assert unhashed == []


@pytest.mark.tc("SEC-DEP-001")
def test_installs_require_hashes_and_npm_ci():
    dockerfile = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")

    assert "pip install --require-hashes -r requirements.txt" in dockerfile
    assert "RUN npm ci" in dockerfile
    for workflow in (ROOT / ".github" / "workflows").glob("*.yml"):
        for line in workflow.read_text(encoding="utf-8").splitlines():
            if re.search(r"\bpip install\b.*-r\s", line):
                assert "--require-hashes" in line, f"{workflow.name}: {line.strip()}"


@pytest.mark.tc("REG-048")
def test_every_workflow_is_valid_yaml_with_jobs():
    workflows = sorted((ROOT / ".github" / "workflows").glob("*.yml"))

    assert workflows
    for workflow in workflows:
        try:
            content = yaml.safe_load(workflow.read_text(encoding="utf-8"))
        except yaml.YAMLError as error:
            pytest.fail(f"{workflow.name}: {error}")
        assert content["jobs"], workflow.name


@pytest.mark.tc("SEC-DEP-001")
def test_lockfiles_are_committed():
    tracked = subprocess.run(
        ["git", "ls-files", "backend/requirements.txt", "backend/requirements-dev.txt", "web/package-lock.json"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.split()  # fmt: skip

    assert sorted(tracked) == ["backend/requirements-dev.txt", "backend/requirements.txt", "web/package-lock.json"]


# ------------------------------------------------------------------------------------------------ SEC-SSRF-001


def _literal_prefix(node: ast.expr) -> str | None:
    """The constant text at the start of a string or f-string; None when it does not start with a constant."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr) and node.values and isinstance(node.values[0], ast.Constant):
        return str(node.values[0].value)
    return None


def _host_allowed(prefix: str | None) -> bool:
    return prefix is not None and urlparse(prefix).scheme == "https" and urlparse(prefix).hostname in ALLOWED_HOSTS


def _call_name(node: ast.Call) -> str:
    return node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")


def _outbound_problems(tree: ast.Module, relative: str) -> list[str]:
    functions = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    problems = []
    for function in functions.values():
        parameters = [argument.arg for argument in function.args.args + function.args.kwonlyargs]
        locals_ = {
            target.id: node.value
            for node in ast.walk(function)
            if isinstance(node, ast.Assign)
            for target in node.targets
            if isinstance(target, ast.Name)
        }
        for call in (node for node in ast.walk(function) if isinstance(node, ast.Call)):
            target = call.func
            is_http = _call_name(call) in HTTP_CALLS and (
                (
                    isinstance(target, ast.Attribute)
                    and getattr(target.value, "id", "") in {"httpx", "request", "urllib"}
                )
                or _call_name(call) == "_post_json"
            )
            if not is_http or not call.args:
                continue
            url = call.args[0]
            if isinstance(url, ast.Name) and url.id in locals_:
                url = locals_[url.id]
            if isinstance(url, ast.Name) and url.id in parameters:
                index = parameters.index(url.id)
                callers = [
                    node
                    for node in ast.walk(tree)
                    if isinstance(node, ast.Call) and _call_name(node) == function.name and len(node.args) > index
                ]
                problems += [
                    f"{relative}:{caller.lineno} passes a URL that is not a fixed allowed host"
                    for caller in callers
                    if not _host_allowed(_literal_prefix(caller.args[index]))
                ]
                if not callers:
                    problems.append(f"{relative}:{call.lineno} sends to a URL parameter nobody in the module sets")
            elif not _host_allowed(_literal_prefix(url)):
                problems.append(f"{relative}:{call.lineno} sends to a URL that does not start with an allowed host")
    return problems


@pytest.mark.tc("SEC-SSRF-001")
def test_outbound_calls_go_only_to_fixed_allowed_hosts():
    problems = []
    for path in APP.rglob("*.py"):
        problems += _outbound_problems(ast.parse(path.read_text(encoding="utf-8")), path.relative_to(ROOT).as_posix())

    assert problems == []


@pytest.mark.tc("SEC-SSRF-001")
def test_every_url_literal_names_an_allowed_host():
    hosts = set()
    for path in APP.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            prefix = _literal_prefix(node) if isinstance(node, (ast.Constant, ast.JoinedStr)) else None
            if prefix and prefix.startswith(("http://", "https://")) and prefix not in {"http://", "https://"}:
                hosts.add(urlparse(prefix).hostname)  # a bare scheme is a check such as startswith("https://")

    assert hosts <= ALLOWED_HOSTS


@pytest.mark.tc("SEC-SSRF-001")
def test_no_request_field_takes_a_url_or_redirect():
    suspicious = re.compile(r"^\s+(\w*(?:url|uri|redirect|callback|webhook)\w*)\s*:", re.IGNORECASE | re.MULTILINE)
    found = {
        f"{path.name}:{match.group(1)}"
        for path in (APP / "schemas").glob("*.py")
        for match in suspicious.finditer(path.read_text(encoding="utf-8"))
    }

    assert not {item for item in found if not item.endswith(("image_url", "logo_url", "avatar_url", "photo_url"))}


@pytest.mark.tc("SEC-SSRF-001")
def test_the_checker_catches_a_user_controlled_url():
    tree = ast.parse(
        "import httpx\n"
        "def fetch(url):\n    return httpx.get(url)\n"
        "def route(body):\n    return fetch(body.url)\n"
        "def evil():\n    return httpx.post('https://evil.example/x')\n"
    )

    assert len(_outbound_problems(tree, "sample.py")) == 2
