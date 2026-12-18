"""Start a local S3 server (moto) with the test bucket, so the S3 storage tests run instead of skipping.

    python scripts/s3_test_server.py           # make s3-test-server
    python scripts/s3_test_server.py --stop

The tests read S3_TEST_ENDPOINT, S3_TEST_BUCKET, S3_TEST_KEY and S3_TEST_SECRET; this script uses the same variables
(defaults: http://localhost:9000, adbanao-test, ci-key, ci-secret) and prints the lines to export. The server runs in
the background and writes reports/logs/moto.log; its pid is kept in reports/.moto.pid for --stop.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

import boto3  # dev dependency (backend/requirements-dev.txt), like moto

ROOT = Path(__file__).resolve().parents[1]
PID_FILE = ROOT / "reports" / ".moto.pid"
LOG_FILE = ROOT / "reports" / "logs" / "moto.log"
DEFAULTS = {
    "S3_TEST_ENDPOINT": "http://localhost:9000",
    "S3_TEST_BUCKET": "adbanao-test",
    "S3_TEST_KEY": "ci-key",
    "S3_TEST_SECRET": "ci-secret",
}


def settings() -> dict[str, str]:
    """The S3_TEST_* values from the environment, with the defaults for any that are missing."""
    return {name: os.environ.get(name) or default for name, default in DEFAULTS.items()}


def answers(endpoint: str) -> bool:
    """Whether something serves HTTP at the endpoint (moto answers / with a bucket listing)."""
    try:
        with urllib.request.urlopen(endpoint, timeout=2):
            return True
    except urllib.error.HTTPError:
        return True
    except OSError:
        return False


def start(values: dict[str, str]) -> int:
    """Start moto unless the endpoint already answers, then create the bucket; returns the exit code."""
    endpoint = values["S3_TEST_ENDPOINT"]
    if not answers(endpoint):
        server = shutil.which("moto_server", path=str(Path(sys.executable).parent)) or shutil.which("moto_server")
        if server is None:
            print("moto_server is not installed (it comes with backend/requirements-dev.txt)")
            return 1
        address = urlparse(endpoint)
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("w", encoding="utf-8") as log:
            process = subprocess.Popen(
                [server, "-H", address.hostname or "127.0.0.1", "-p", str(address.port or 9000)],
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,  # keeps running after this script and make exit
            )
        PID_FILE.write_text(str(process.pid), encoding="utf-8")
        deadline = time.monotonic() + 30
        while not answers(endpoint):
            if process.poll() is not None or time.monotonic() > deadline:
                print(f"moto did not start at {endpoint}; see {LOG_FILE.relative_to(ROOT)}")
                return 1
            time.sleep(0.5)  # polling a server this script just started; there is no event to wait on
    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=values["S3_TEST_KEY"],
        aws_secret_access_key=values["S3_TEST_SECRET"],
        region_name="us-east-1",
    )
    existing = {bucket["Name"] for bucket in client.list_buckets().get("Buckets", [])}
    if values["S3_TEST_BUCKET"] not in existing:
        client.create_bucket(Bucket=values["S3_TEST_BUCKET"])
    print(f"S3 test server at {endpoint} with bucket {values['S3_TEST_BUCKET']}. For the tests:")
    for name, value in values.items():
        print(f"  export {name}={value}")
    return 0


def stop() -> int:
    """Stop the server this script started; returns the exit code."""
    if not PID_FILE.is_file():
        print("no S3 test server was started by this script")
        return 0
    pid = int(PID_FILE.read_text(encoding="utf-8"))
    with contextlib.suppress(OSError):  # it may have stopped already
        os.kill(pid, signal.SIGTERM)
    PID_FILE.unlink()
    print(f"stopped the S3 test server (pid {pid})")
    return 0


def main(argv: list[str]) -> int:
    """Start or stop the server, as the command line says; returns the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--stop", action="store_true", help="stop the server this script started")
    arguments = parser.parse_args(argv)
    return stop() if arguments.stop else start(settings())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
