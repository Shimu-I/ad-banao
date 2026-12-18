"""Check that the built API image can call the outside services (P1-22, REG-018).

    python scripts/check_image.py            # use the existing adbanao-test image
    python scripts/check_image.py --build    # build it from backend/Dockerfile first

The providers import httpx only when they make a call, so an image whose lock lacks httpx starts and passes its
health check, and every AI, photo-check and mail call then falls back in silence. This script runs a short probe
inside the image with no network (`--network none`): it starts a fake JSON service on the container's loopback and
sends one request to it through the app's own HTTP helper (app.providers.llm._post_json), then imports httpx the way
the mail and vision providers do. Exit code 0 when the request reached the fake, 1 otherwise, 2 when Docker or the
image is missing.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from security_gate import IMAGE, GateError, build_image  # same image and build as the trivy scan

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = "probe: request reached the fake provider"

# Runs as `python -c` inside the image. The fake answers every POST with a JSON body naming the path it saw, so the
# reply proves the request went through httpx to the fake and back.
PROBE = """
import importlib, json, threading
from http.server import BaseHTTPRequestHandler, HTTPServer

class Fake(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        body = json.dumps({"seen": self.path}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

server = HTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=server.serve_forever, daemon=True).start()
from app.providers.llm import _post_json
reply = _post_json(f"http://127.0.0.1:{server.server_port}/v1/probe", headers={}, body={"probe": True}, timeout=10)
assert reply == {"seen": "/v1/probe"}, reply
for module in ("app.providers.mail", "app.providers.vision"):
    importlib.import_module(module)
importlib.import_module("httpx")
print("probe: request reached the fake provider")
"""


def docker() -> str | None:
    """The docker command when its daemon answers, else None."""
    path = shutil.which("docker")
    if not path or subprocess.run([path, "info"], capture_output=True, check=False).returncode != 0:
        return None
    return path


def build(command: str) -> bool:
    """Build IMAGE the way scripts/security_gate.py does (a staged context when buildx is missing); True on success."""
    try:
        build_image(command)
    except GateError as error:
        print(error)
        return False
    return True


def probe(command: str) -> tuple[bool, str]:
    """Run the probe in IMAGE without network.

    Returns:
        Whether the request reached the fake, and the probe's last output line (the error when it failed).
    """
    process = subprocess.run(
        [command, "run", "--rm", "--network", "none", "--entrypoint", "python", IMAGE, "-c", PROBE],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    lines = (process.stdout + process.stderr).strip().splitlines()
    last = lines[-1] if lines else f"exit {process.returncode}, no output"
    return process.returncode == 0 and EXPECTED in process.stdout, last


def main(argv: list[str]) -> int:
    """Run the check; returns the exit code described in the module docstring."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--build", action="store_true", help="build the image from backend/Dockerfile first")
    arguments = parser.parse_args(argv)
    command = docker()
    if command is None:
        print("REG-018 | backend/Dockerfile | Docker is not available (start the daemon)")
        return 2
    if arguments.build and not build(command):
        print("REG-018 | backend/Dockerfile | the image did not build")
        return 1
    if subprocess.run([command, "image", "inspect", IMAGE], capture_output=True, check=False).returncode != 0:
        print(f"REG-018 | backend/Dockerfile | image {IMAGE} is missing (run with --build)")
        return 2
    ok, detail = probe(command)
    if not ok:
        print(f"REG-018 | backend/requirements.txt | the image cannot call a provider: {detail}")
        return 1
    print(f"image {IMAGE}: {detail}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
