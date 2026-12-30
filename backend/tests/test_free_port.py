"""free_port.py must only ever stop AdBanao's own servers."""

import importlib.util
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "free_port.py"


def load():
    spec = importlib.util.spec_from_file_location("free_port", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.tc("LINT-ALL-026")
def test_recognises_our_servers_only():
    fp = load()
    assert fp.is_adbanao(f"{ROOT}/.venv/bin/python -m uvicorn app.main:app --port 8000")
    assert not fp.is_adbanao("/usr/bin/python3 -m uvicorn app.main:app --port 8000")  # someone else's project
    assert not fp.is_adbanao("postgres: main")
    assert not fp.is_adbanao("python -m http.server 8000")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.mark.tc("LINT-ALL-026")
def test_a_foreign_program_is_left_running():
    port = free_port()
    other = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(50):
            time.sleep(0.1)
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
        r = subprocess.run([sys.executable, str(SCRIPT), str(port)], capture_output=True, text=True, check=False)
        assert r.returncode == 2
        assert "did not touch it" in r.stdout
        assert other.poll() is None  # still running
    finally:
        other.kill()
        other.wait()


LISTENER = (
    "import socket,sys,time;s=socket.socket();s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);"
    "s.bind(('127.0.0.1',int(sys.argv[1])));s.listen();time.sleep(60)"
)


@pytest.mark.tc("LINT-ALL-026")
def test_our_own_server_is_stopped():
    port = free_port()
    # A stand-in whose command line looks like our API (the marker and the repository path), without needing uvicorn.
    ours = subprocess.Popen(
        [sys.executable, "-c", LISTENER, str(port), "app.main:app", str(ROOT)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(50):
            time.sleep(0.1)
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
        r = subprocess.run([sys.executable, str(SCRIPT), str(port)], capture_output=True, text=True, check=False)
        assert r.returncode == 0, r.stdout
        assert "stopped the old AdBanao server" in r.stdout
        ours.wait(timeout=5)
    finally:
        if ours.poll() is None:
            ours.kill()
