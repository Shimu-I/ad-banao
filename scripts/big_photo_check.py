#!/usr/bin/env python3
"""Check that a big phone photo does not crash the server (P0-06). Needs Pillow (in the backend requirements).

    python scripts/big_photo_check.py https://adbanao.onrender.com demo@example.com

Makes a 16-megapixel JPEG in memory (about 5 MB), signs in, makes a throw-away brand and product, uploads the photo,
creates an ad and edits it 5 times. Prints the time of each step and exits 1 on any failure, such as a 502 when the
server runs out of memory. The password comes from the third argument, BIG_PHOTO_PASSWORD, or a prompt, and is never
printed. Watch the service's memory graph in the Render dashboard while it runs: the goal is under 450 MB.
"""

import getpass
import http.cookiejar
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable

from PIL import Image

WIDTH, HEIGHT = 4928, 3264  # 16.1 MP, a common 3:2 camera sensor size
EDITS = 5
ARGS_WITH_PASSWORD = 4  # script, base url, email, password

Send = Callable[..., tuple[int, object]]


def big_jpeg() -> bytes:
    """A 16 MP photo-like JPEG: smooth colour with fine grain, so it is several MB like a real phone photo."""
    grain = [Image.effect_noise((WIDTH, HEIGHT), sigma) for sigma in (40, 50, 60)]
    picture = Image.merge("RGB", grain)
    buffer = io.BytesIO()
    picture.save(buffer, "JPEG", quality=55)  # about 5 MB, like the photo named in the P0-06 check
    return buffer.getvalue()


def http_sender(base_url: str, timeout: float = 120.0) -> Send:
    """send(method, path, body=None, file=None) over HTTP, keeping the sign-in cookie. `file` is (name, bytes, type)."""
    base = base_url.rstrip("/")
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def send(
        method: str, path: str, body: object = None, file: tuple[str, bytes, str] | None = None
    ) -> tuple[int, object]:
        data, headers = None, {}
        if body is not None:
            data, headers = json.dumps(body).encode(), {"Content-Type": "application/json"}
        if file is not None:
            boundary = uuid.uuid4().hex
            name, content, ctype = file
            head = (
                f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
                f"Content-Type: {ctype}\r\n\r\n"
            ).encode()
            data = head + content + f"\r\n--{boundary}--\r\n".encode()
            headers = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
        request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
        try:
            with opener.open(request, timeout=timeout) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            return error.code, None

    return send


def run(send: Send, email: str, password: str, photo: bytes, out: Callable[[str], None] = print) -> int:
    """Run the check through `send`. Returns the exit code."""
    out(f"photo: {WIDTH}x{HEIGHT} ({WIDTH * HEIGHT / 1e6:.1f} MP), {len(photo) / 1e6:.1f} MB")

    def step(label: str, expected: int, method: str, path: str, **kwargs: object) -> dict:
        started = time.monotonic()
        status, body = send(method, path, **kwargs)
        out(f"{'PASS' if status == expected else 'FAIL'} {label}: HTTP {status} in {time.monotonic() - started:.1f} s")
        if status != expected:
            raise RuntimeError(label)
        return body if isinstance(body, dict) else {}

    brand: dict = {}
    product: dict = {}
    try:
        step("sign in", 200, "POST", "/api/v1/auth/login", body={"email": email, "password": password})
        brand = step(
            "make brand", 201, "POST", "/api/v1/brands", body={"name": f"Big photo check {time.strftime('%H%M%S')}"}
        )
        product = step(
            "make product", 201, "POST", "/api/v1/products",
            body={"brand_id": brand.get("id"), "name": "Mustard Oil", "price": "285", "key_features": ["Cold pressed"]},
        )  # fmt: skip
        pid = product.get("id")
        step("upload 16 MP photo", 200, "POST", f"/api/v1/products/{pid}/image", file=("big.jpg", photo, "image/jpeg"))
        ad = step("create ad", 201, "POST", f"/api/v1/products/{pid}/ads", body={})
        for n in range(1, EDITS + 1):
            step(
                f"edit {n} of {EDITS}",
                200,
                "PATCH",
                f"/api/v1/ads/{ad.get('id')}",
                body={"tagline": f"Cold pressed, edit {n}"},
            )
    except RuntimeError:
        return 1
    finally:
        # Archived, not deleted, so the account's lists stay tidy without removing any history.
        if "id" in product:
            send("POST", f"/api/v1/products/{product['id']}/archive")
        if "id" in brand:
            send("POST", f"/api/v1/brands/{brand['id']}/archive")
    out("PASS no failures. Now read the memory graph in the Render dashboard (goal: under 450 MB).")
    return 0


def main(argv: list[str]) -> int:
    """Run the check with the command-line arguments; returns the exit code."""
    if len(argv) not in (3, 4):
        print(__doc__)
        return 2
    password = (
        argv[3]
        if len(argv) == ARGS_WITH_PASSWORD
        else os.environ.get("BIG_PHOTO_PASSWORD") or getpass.getpass("Password: ")
    )
    return run(http_sender(argv[1]), argv[2], password, big_jpeg())


if __name__ == "__main__":
    sys.exit(main(sys.argv))
