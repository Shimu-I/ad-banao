"""Run the API image with production settings and check it behaves (the CI docker-image job; P1-09).

    python scripts/image_runtime_check.py --build   # make image-check
    python scripts/image_runtime_check.py           # use the existing adbanao-test image

It starts a throw-away PostgreSQL container (production settings refuse the development password of compose.yml's db),
then the image against it on the host network, and checks: migrations ran, the pages and the health routes answer,
errors carry a request id, the process is not root, the demo accounts and the settings-made admin behave, an upload
is kept in the database, and unsafe settings stop the container. Both containers are removed at the end. Failures are
printed as `- | where | reason`, the form scripts/verify.py reads; exit code 1 on any failure, 2 without Docker.
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import secrets
import socket
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
import zlib
from collections.abc import Callable
from dataclasses import dataclass, field
from http import HTTPStatus

from csrf_client import csrf_opener
from security_gate import IMAGE, GateError, build_image, docker  # the image trivy scans, built the same way

POSTGRES_IMAGE = "postgres:19"
DB_CONTAINER = "adbanao-image-check-db"
API_CONTAINER = "adbanao-image-check-api"
ADMIN = {"email": "ci-admin@example.test", "password": "ci-only-admin-pass", "secret_word": "ci-only-secret-word"}


@dataclass
class Report:
    """The checks that failed, in the order they ran."""

    failures: list[str] = field(default_factory=list)

    def check(self, label: str, ok: bool, detail: object = "") -> None:
        """Print one PASS or FAIL line and remember a failure."""
        print(("PASS  " if ok else "FAIL  ") + label + ("" if ok else f"   -> {detail}"))
        if not ok:
            self.failures.append(f"- | {IMAGE} | {label}: {detail}"[:300])


@dataclass(frozen=True)
class Response:
    """What one HTTP request returned."""

    status: int
    headers: dict[str, str]
    text: str

    def json(self) -> dict[str, object]:
        """The body as a JSON object ({} when it is not one)."""
        try:
            value = json.loads(self.text)
        except ValueError:
            return {}
        return value if isinstance(value, dict) else {}


class LocalhostIsSecure(http.cookiejar.DefaultCookiePolicy):
    """Send Secure cookies over http:// too: the check talks to the image on localhost, where browsers do the same."""

    def return_ok_secure(self, cookie: http.cookiejar.Cookie, request: urllib.request.Request) -> bool:
        """Allow every Secure cookie (only the local image is ever contacted)."""
        return True


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Hand redirects back as responses, so a check can see the 307 itself."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        """Follow no redirect."""
        return None


class Client:
    """One browser-like client with its own cookies; it shows redirects instead of following them."""

    def __init__(self, base: str) -> None:
        """Keep the base address and start an empty cookie jar."""
        self.base = base
        self.opener = csrf_opener(http.cookiejar.CookieJar(LocalhostIsSecure()), NoRedirect())

    def request(self, method: str, path: str, body: object = None, upload: tuple[bytes, str] | None = None) -> Response:
        """Send a JSON body or an upload (raw body and content type); status 0 when nothing answered."""
        data, headers = None, {}
        if body is not None:
            data, headers = json.dumps(body).encode(), {"Content-Type": "application/json"}
        if upload is not None:
            data, headers = upload[0], {"Content-Type": upload[1]}
        request = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=20) as response:
                return Response(response.status, dict(response.headers), response.read().decode())
        except urllib.error.HTTPError as error:
            return Response(error.code, dict(error.headers), error.read().decode())
        except OSError as error:  # not listening (yet), or the connection dropped: status 0, never a crash
            return Response(0, {}, str(error))


def free_port() -> int:
    """A TCP port nothing listens on right now."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def png(size: int = 100) -> bytes:
    """A plain red square PNG, written by hand so the check needs no image library."""
    raw = b"".join(b"\x00" + b"\xc8\x32\x32" * size for _ in range(size))

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))

    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def multipart(filename: str, content: bytes, content_type: str) -> tuple[bytes, str]:
    """A one-file multipart/form-data body and its content type."""
    boundary = uuid.uuid4().hex
    head = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode()
    return head + content + f"\r\n--{boundary}--\r\n".encode(), f"multipart/form-data; boundary={boundary}"


class Stack:
    """The throw-away database and API containers."""

    def __init__(self, command: str) -> None:
        """Pick a port and a password for this run."""
        self.command = command
        self.port = free_port()
        self.api_port = free_port()
        self.password = secrets.token_urlsafe(16)
        self.database_url = f"postgresql://adbanao:{self.password}@localhost:{self.port}/adbanao"

    def docker(self, *arguments: str, check: bool = False) -> subprocess.CompletedProcess[str]:
        """Run one docker command and return its result."""
        return subprocess.run([self.command, *arguments], capture_output=True, text=True, check=check)

    def start_database(self) -> bool:
        """Start PostgreSQL and wait until it takes connections; False when it does not come up."""
        self.docker("rm", "-f", DB_CONTAINER)
        started = self.docker(
            "run", "-d", "--name", DB_CONTAINER, "-p", f"127.0.0.1:{self.port}:5432",
            "-e", "POSTGRES_USER=adbanao", "-e", f"POSTGRES_PASSWORD={self.password}", "-e", "POSTGRES_DB=adbanao",
            POSTGRES_IMAGE,
        )  # fmt: skip
        if started.returncode != 0:
            print(started.stderr.strip())
            return False
        return self._wait(lambda: self.docker("exec", DB_CONTAINER, "pg_isready", "-U", "adbanao").returncode == 0)

    def api_environment(self) -> list[str]:
        """The production settings the image runs with, as docker -e options."""
        values = {
            "DATABASE_URL": self.database_url,
            "FRONTEND_ORIGIN": "https://app.example.com",
            "STORAGE_BACKEND": "database",
            "SEED_DEMO": "true",
            "ADMIN_BOOTSTRAP_EMAIL": ADMIN["email"],
            "ADMIN_BOOTSTRAP_PASSWORD": ADMIN["password"],
            "ADMIN_BOOTSTRAP_SECRET_WORD": ADMIN["secret_word"],
            "PORT": str(self.api_port),
            # Sign-up refuses reserved domains in production; the check stays offline, so no MX lookup either.
            "EMAIL_DNS_CHECK": "false",
        }
        return [option for name, value in values.items() for option in ("-e", f"{name}={value}")]

    @property
    def base(self) -> str:
        """The API's address on the host."""
        return f"http://localhost:{self.api_port}"

    def start_api(self) -> bool:
        """Start the image on the host network and wait for /health; False when it does not answer."""
        self.docker("rm", "-f", API_CONTAINER)
        started = self.docker("run", "-d", "--name", API_CONTAINER, "--network", "host", *self.api_environment(), IMAGE)
        if started.returncode != 0:
            print(started.stderr.strip())
            return False
        return self._wait(self._healthy)

    def _healthy(self) -> bool:
        running = self.docker("inspect", "-f", "{{.State.Running}}", API_CONTAINER).stdout.strip() == "true"
        return running and Client(self.base).request("GET", "/health").status == HTTPStatus.OK

    def stored_files(self) -> int:
        """How many rows the stored_files table holds."""
        result = self.docker(
            "exec", DB_CONTAINER, "psql", "-U", "adbanao", "-d", "adbanao", "-tAc", "select count(*) from stored_files"
        )
        return int(result.stdout.strip() or -1)

    def logs(self) -> str:
        """The API container's output."""
        result = self.docker("logs", API_CONTAINER)
        return result.stdout + result.stderr

    def stop(self) -> None:
        """Remove both containers."""
        self.docker("rm", "-f", API_CONTAINER)
        self.docker("rm", "-f", DB_CONTAINER)

    @staticmethod
    def _wait(ready: Callable[[], bool], seconds: float = 60) -> bool:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if ready():
                return True
            time.sleep(1)  # polling a container this script started; docker offers no readiness event here
        return False


def check_basics(report: Report, stack: Stack, base: str) -> None:
    """Pages, health, the error format, the user the process runs as, and the migrations."""
    client = Client(base)
    for name, path in (("home", "/"), ("admin sign-in", "/admin-login"), ("profile", "/profile")):
        page = client.request("GET", path)
        served = page.status == HTTPStatus.OK and "<html" in page.text.lower()
        report.check(f"the {name} page is served", served, page.status)
    moved = client.request("GET", "/next/profile")
    leads = moved.status == HTTPStatus.PERMANENT_REDIRECT and moved.headers.get("location") == "/profile"
    report.check("an address under /next/ leads to the page", leads, moved.status)
    health = client.request("GET", "/health")
    report.check("health says production", health.json().get("environment") == "production", health.text)
    ready = client.request("GET", "/health/ready")
    report.check("the API is ready", ready.status == HTTPStatus.OK, ready.text)
    report.check("Bangla letters are joined", ready.json().get("checks", {}).get("text_shaping") == "ok", ready.text)
    report.check("the database answers", client.request("GET", "/health/db").status == HTTPStatus.OK)
    me = client.request("GET", "/api/v1/users/me")
    headers = {name.lower() for name in me.headers}
    report.check("a signed-out call is refused with 401", me.status == HTTPStatus.UNAUTHORIZED, me.status)
    report.check(
        "errors carry a request id", "request_id" in me.json().get("error", {}) and "x-request-id" in headers, me.text
    )
    uid = stack.docker("exec", API_CONTAINER, "id", "-u").stdout.strip()
    report.check("the API does not run as root", uid not in ("", "0"), uid)
    report.check("the migrations ran at start", "Applying database migrations" in stack.logs())


def check_accounts(report: Report, base: str) -> None:
    """The seeded demo user, the settings-made admin, and the suspended demo user."""
    user = Client(base).request(
        "POST", "/api/v1/auth/login", {"email": "rina@demo.adbanao.test", "password": "Demo-pass-123"}
    )
    report.check("a demo user signs in as a user", user.json().get("role") == "user", user.text)
    admin = Client(base)
    signed_in = admin.request("POST", "/api/v1/auth/admin-login", ADMIN)
    report.check("the settings-made admin signs in as admin", signed_in.json().get("role") == "admin", signed_in.text)
    activity = admin.request("GET", "/api/v1/admin/activity?page_size=5")
    report.check("the admin sees sign-ins in the activity log", "login" in activity.text, activity.status)
    suspended = Client(base).request(
        "POST", "/api/v1/auth/login", {"email": "sabbir@demo.adbanao.test", "password": "Demo-pass-123"}
    )
    report.check("the suspended demo user is refused", suspended.status == HTTPStatus.FORBIDDEN, suspended.status)


def check_upload(report: Report, stack: Stack, base: str) -> None:
    """A brand logo upload is kept in the database (STORAGE_BACKEND=database)."""
    before = stack.stored_files()
    client = Client(base)
    email = f"ci-{uuid.uuid4().hex[:8]}@image-check.adbanao.net"  # no mail goes out: the image has no mail keys
    signup = client.request(
        "POST", "/api/v1/auth/signup", {"email": email, "password": "ci-Password-123", "display_name": "CI"}
    )
    report.check("a new user signs up", signup.status == HTTPStatus.CREATED, signup.text)
    brand = client.request("POST", "/api/v1/brands", {"name": "CI Brand"})
    brand_id = brand.json().get("id")
    report.check("a brand is created", brand.status == HTTPStatus.CREATED, brand.text)
    upload = client.request("POST", f"/api/v1/brands/{brand_id}/logo", upload=multipart("logo.png", png(), "image/png"))
    report.check("a logo upload is accepted", "brands/" in upload.text, upload.text)
    report.check("the upload is a row in stored_files", stack.stored_files() == before + 1, stack.stored_files())


def check_unsafe_settings(report: Report, stack: Stack) -> None:
    """An http:// FRONTEND_ORIGIN in production stops the container."""
    result = stack.docker(
        "run", "--rm", "-e", "RUN_MIGRATIONS=false", "-e", "FRONTEND_ORIGIN=http://app.example.com",
        "-e", "STORAGE_BACKEND=database", "-e", f"DATABASE_URL={stack.database_url}", IMAGE,
    )  # fmt: skip
    report.check("an http:// FRONTEND_ORIGIN stops the container", result.returncode != 0, "the container started")


def main(argv: list[str]) -> int:
    """Run every check; returns the exit code described in the module docstring."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--build", action="store_true", help="build the image from backend/Dockerfile first")
    arguments = parser.parse_args(argv)
    try:
        command = docker()
        if arguments.build:
            build_image(command)
    except GateError as error:
        print(f"- | backend/Dockerfile | {error}")
        return 2 if "not available" in str(error) else 1
    stack = Stack(command)
    report = Report()
    base = stack.base
    try:
        if not stack.start_database():
            report.check("the throw-away PostgreSQL starts", False, "no answer within 60 s")
        elif not stack.start_api():
            report.check("the image starts and answers /health", False, stack.logs()[-500:])
        else:
            check_basics(report, stack, base)
            check_accounts(report, base)
            check_upload(report, stack, base)
            check_unsafe_settings(report, stack)
        if report.failures:
            print(stack.logs()[-3000:])
    finally:
        stack.stop()
    for failure in report.failures:
        print(failure)
    return 1 if report.failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
