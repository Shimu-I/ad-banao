"""Python formatting and lint gates (LINT-PY-001, LINT-PY-002 in docs/testing/lint-static.md; P1-02)."""

import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
PYPROJECT = ROOT / "pyproject.toml"
REQUIRED_RULE_SETS = {
    "E", "F", "W", "I", "UP", "B", "SIM", "RUF", "S", "N", "PL", "ANN", "ASYNC", "PT", "DTZ", "TRY", "ERA", "D",
}  # fmt: skip
TASK_TAG = re.compile(r"#\s*(?:TODO\()?P\d+-\d{2}\b")


def _ruff(*args):
    return subprocess.run(
        [sys.executable, "-m", "ruff", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False
    )


@pytest.mark.tc("LINT-PY-001")
def test_backend_and_scripts_are_formatted():
    result = _ruff("format", "--check", "backend", "scripts")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.tc("LINT-PY-002")
def test_lint_rule_sets_are_enabled_with_google_docstrings():
    lint = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["tool"]["ruff"]["lint"]
    assert set(lint["select"]) >= REQUIRED_RULE_SETS
    assert lint["pydocstyle"]["convention"] == "google"
    assert "E501" not in lint.get("ignore", [])


@pytest.mark.tc("LINT-PY-002")
def test_every_ignore_entry_names_a_task():
    text = PYPROJECT.read_text(encoding="utf-8")
    lint = tomllib.loads(text)["tool"]["ruff"]["lint"]
    section = text[text.index("[tool.ruff.lint]") : text.index("[tool.mypy]")]
    ignore_block = section[section.index("\nignore = [") : section.index("\n]", section.index("\nignore = ["))]
    untagged = []
    for rule in lint.get("ignore", []):
        line = next(line for line in ignore_block.splitlines() if line.strip().startswith(f'"{rule}"'))
        if not TASK_TAG.search(line):
            untagged.append(rule)
    for path in lint.get("per-file-ignores", {}):
        line = next(line for line in section.splitlines() if line.startswith(f'"{path}"'))
        if not TASK_TAG.search(line):
            untagged.append(path)
    assert untagged == []


@pytest.mark.tc("LINT-PY-002")
def test_backend_and_scripts_pass_the_lint_rules():
    result = _ruff("check", "--no-cache", "--output-format", "concise", "backend", "scripts")
    assert result.returncode == 0, result.stdout[-4000:] + result.stderr


IGNORE_COMMENT = re.compile(r"#\s*type:\s*ignore(?P<code>\[[a-z0-9-, ]+\])?(?P<rest>.*)")


@pytest.mark.tc("LINT-PY-003")
def test_mypy_is_strict_with_the_pydantic_plugin():
    mypy = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["tool"]["mypy"]
    assert mypy.get("strict") is True
    assert "pydantic.mypy" in mypy.get("plugins", [])
    assert mypy.get("files") == ["backend/app"]


@pytest.mark.tc("LINT-PY-003")
def test_every_type_ignore_has_an_error_code_and_a_reason():
    bad = []
    for path in (ROOT / "backend" / "app").rglob("*.py"):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            match = IGNORE_COMMENT.search(line)
            if match and (not match.group("code") or not match.group("rest").strip(" -:#")):
                bad.append(f"{path.relative_to(ROOT)}:{number}")
    assert bad == []


@pytest.mark.tc("LINT-PY-003")
def test_backend_app_passes_strict_mypy():
    result = subprocess.run(
        [sys.executable, "-m", "mypy"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False
    )
    assert result.returncode == 0, result.stdout[-4000:] + result.stderr


LAYERS = ["app.api", "app.services", "(app.ai) : app.rendering : (app.jobs) : (app.repositories) : app.providers"]
DOMAIN_FORBIDDEN = {"sqlalchemy", "fastapi", "httpx", "app.db", "app.api", "app.providers"}


def _import_contracts():
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["tool"]["importlinter"]


@pytest.mark.tc("LINT-PY-004")
def test_layer_contract_orders_api_services_adapters_domain():
    config = _import_contracts()
    assert config["root_packages"] == ["app"]
    layers = next(contract for contract in config["contracts"] if contract["type"] == "layers")
    assert layers["layers"] == [*LAYERS, "app.domain"]


@pytest.mark.tc("LINT-PY-004")
def test_domain_is_pure_contract_forbids_frameworks_and_adapters():
    config = _import_contracts()
    assert config.get("include_external_packages") is True
    domain = next(contract for contract in config["contracts"] if contract["name"] == "domain is pure")
    assert domain["type"] == "forbidden"
    assert domain["source_modules"] == ["app.domain"]
    assert set(domain["forbidden_modules"]) >= DOMAIN_FORBIDDEN


@pytest.mark.tc("LINT-PY-004")
def test_every_ignored_import_names_a_task():
    text = PYPROJECT.read_text(encoding="utf-8")
    section = text[text.index("[tool.importlinter]") :]
    untagged = []
    for contract in _import_contracts()["contracts"]:
        for ignored in contract.get("ignore_imports", []):
            line = next(line for line in section.splitlines() if line.strip().startswith(f'"{ignored}"'))
            if not TASK_TAG.search(line):
                untagged.append(ignored)
    assert untagged == []


@pytest.mark.tc("LINT-PY-004")
def test_all_import_contracts_are_kept():
    lint_imports = Path(sys.executable).with_name("lint-imports")
    result = subprocess.run(
        [str(lint_imports), "--no-cache", "--no-logo"],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT / "backend")},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stdout[-4000:] + result.stderr


DOCSTRING_RULE = re.compile(r"D\d*")  # pydocstyle codes (D, D1, D103), not DTZ or other D-prefixed sets


@pytest.mark.tc("LINT-PY-006")
def test_missing_docstring_rules_are_not_ignored_for_the_app():
    lint = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["tool"]["ruff"]["lint"]
    assert not any(DOCSTRING_RULE.fullmatch(rule) for rule in lint.get("ignore", []))
    for pattern, rules in lint.get("per-file-ignores", {}).items():
        if pattern.startswith(("backend/app", "backend/**", "**")):
            assert not any(DOCSTRING_RULE.fullmatch(rule) for rule in rules), pattern


@pytest.mark.tc("LINT-PY-006")
def test_every_public_module_class_and_function_in_the_app_is_documented():
    result = _ruff("check", "--no-cache", "--output-format", "concise", "--select", "D", "backend/app")
    assert result.returncode == 0, result.stdout[-4000:] + result.stderr
