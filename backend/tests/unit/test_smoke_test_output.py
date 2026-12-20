"""scripts/smoke_test.py prints Bangla text even when the output encoding cannot hold it (REG-008)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "smoke_test.py"

# Load the script without running it, swap the API checks for one Bangla check, then use its real entry point.
DRIVER = """
import importlib.util, pathlib, sys
sys.path.insert(0, str(pathlib.Path(sys.argv[1]).parent))  # the script imports its sibling csrf_client
spec = importlib.util.spec_from_file_location("smoke_test", sys.argv[1])
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)
smoke.main = lambda: smoke.check("price \\u09f31,299 becomes 1299.00", True)
sys.exit(smoke.run())
"""


@pytest.mark.tc("REG-008")
def test_bangla_check_names_print_when_output_is_cp1252():
    # cp1252 is what Windows uses when the output goes to a pipe or a file instead of the console.
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    result = subprocess.run(
        [sys.executable, "-c", DRIVER, str(SCRIPT)], capture_output=True, env=env, timeout=60, check=False
    )
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert "PASS  price ৳1,299 becomes 1299.00" in result.stdout.decode("utf-8")
