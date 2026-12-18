#!/usr/bin/env python3
"""Check that the deployed app writes ad text with AI, not the basic template. Standard library only.

    python scripts/ai_smoke.py https://adbanao.onrender.com demo@example.com
    python scripts/ai_smoke.py <base_url> <email> <password>

Signs in, makes a throw-away brand and product, calls POST /products/{id}/generate-copy, prints the text's
`source` and archives what it made. Exit 0 when an AI service wrote the text, 1 when the answer is "basic" or a step
failed. Without a password argument it reads AI_SMOKE_PASSWORD, or asks for it, so it need not be typed into the
shell history. The password is never printed.
"""

import getpass
import http.cookiejar
import json
import os
import secrets
import string
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from http import HTTPStatus

ARGS_WITH_PASSWORD = 4  # script, base url, email, password

Send = Callable[..., tuple[int, object]]


def http_sender(base_url: str, timeout: float = 90.0) -> Send:
    """A send(method, path, body) function that keeps the sign-in cookie. The long timeout covers a sleeping server."""
    base = base_url.rstrip("/")
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def send(method: str, path: str, body: object = None) -> tuple[int, object]:
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
        try:
            with opener.open(request, timeout=timeout) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            try:
                return error.code, json.loads(raw) if raw else None
            except ValueError:
                return error.code, None

    return send


def run(send: Send, email: str, password: str, out: Callable[[str], None] = print) -> int:
    """Run the check through `send`. Returns the exit code."""
    status, _ = send("POST", "/api/v1/auth/login", {"email": email, "password": password})
    if status != HTTPStatus.OK:
        out(f"FAIL sign in failed (HTTP {status})")
        return 1
    # Letters only: models often quote the brand, and a digit stamp such as 20261216-192747 looks like a phone
    # number to the grounding checks, which then reject every reply and the run fails for the wrong reason.
    tag = "".join(secrets.choice(string.ascii_lowercase) for _ in range(6))
    status, brand = send("POST", "/api/v1/brands", {"name": f"AI smoke {tag}"})
    if status != HTTPStatus.CREATED or not isinstance(brand, dict):
        out(f"FAIL could not make the test brand (HTTP {status})")
        return 1
    product: object = None
    try:
        status, product = send(
            "POST",
            "/api/v1/products",
            {
                "brand_id": brand["id"],
                "name": "Mustard Oil",
                "price": "285",
                "unit": "500 g",
                "key_features": ["Cold pressed"],
            },
        )
        if status != HTTPStatus.CREATED or not isinstance(product, dict):
            out(f"FAIL could not make the test product (HTTP {status})")
            return 1
        status, copy = send("POST", f"/api/v1/products/{product['id']}/generate-copy", {"language": "en"})
        if status != HTTPStatus.OK or not isinstance(copy, dict):
            out(f"FAIL generate-copy answered HTTP {status}")
            return 1
        source = copy.get("source")
        out(f"source: {source}")
        for warning in copy.get("warnings") or []:
            out(f"  warning: {warning}")
        if source == "basic":
            out("FAIL the text is the basic template: no AI service answered (check the keys and model names)")
            return 1
        out(f"PASS AI text written by {source}")
        return 0
    finally:
        # Archived, not deleted, so the demo account's lists stay tidy without removing any history.
        if isinstance(product, dict) and "id" in product:
            send("POST", f"/api/v1/products/{product['id']}/archive")
        send("POST", f"/api/v1/brands/{brand['id']}/archive")


def main(argv: list[str]) -> int:
    """Run the smoke check with the command-line arguments; returns the exit code."""
    if len(argv) not in (3, 4):
        print(__doc__)
        return 2
    base_url, email = argv[1], argv[2]
    password = (
        argv[3]
        if len(argv) == ARGS_WITH_PASSWORD
        else os.environ.get("AI_SMOKE_PASSWORD") or getpass.getpass("Password: ")
    )
    return run(http_sender(base_url), email, password)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
