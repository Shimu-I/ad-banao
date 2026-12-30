"""The runtime lock (backend/requirements.txt) must pin every third-party package the app imports (REG-018)."""

import ast
import re
import sys
from importlib.metadata import packages_distributions
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
APP = ROOT / "backend" / "app"


def _imported_top_level_modules() -> set[str]:
    names: set[str] = set()
    for path in APP.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names.add(node.module.split(".")[0])
    return {name for name in names if name != "app" and name not in sys.stdlib_module_names}


def _pinned(lock_text: str) -> set[str]:
    # Lock lines look like `httpx==0.29.0 \`; compare normalised distribution names (PEP 503).
    found = re.findall(r"^([A-Za-z0-9_.\-]+)==", lock_text, flags=re.MULTILINE)
    return {re.sub(r"[-_.]+", "-", name).lower() for name in found}


def missing_from_lock(lock_text: str) -> set[str]:
    """Return the imported modules whose distribution is not pinned in `lock_text`."""
    pinned = _pinned(lock_text)
    distributions = packages_distributions()
    missing: set[str] = set()
    for module in _imported_top_level_modules():
        owners = {re.sub(r"[-_.]+", "-", dist).lower() for dist in distributions.get(module, [module])}
        if not owners & pinned:
            missing.add(module)
    return missing


@pytest.mark.tc("REG-018")
def test_runtime_lock_pins_every_package_the_app_imports():
    # The Docker image installs only requirements.txt; httpx came only through the dev lock, so AI and mail broke.
    lock = (ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8")

    assert missing_from_lock(lock) == set()


@pytest.mark.tc("REG-029", "SEC-LOG-001")
def test_the_container_does_not_log_query_strings():
    entrypoint = (ROOT / "backend" / "docker-entrypoint.sh").read_text(encoding="utf-8")
    assert "--no-access-log" in entrypoint
