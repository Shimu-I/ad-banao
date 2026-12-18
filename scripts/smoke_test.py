#!/usr/bin/env python3
"""Try the running API like a user would. Standard library only (Pillow is used for the test photo).

    python scripts/smoke_test.py http://localhost:8000

Prints one PASS or FAIL line per check and exits with 1 if anything failed.
"""

import http.cookiejar
import io
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from typing import Any

from PIL import Image  # installed with the backend requirements

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
results: list[tuple[bool, str]] = []


def new_client() -> urllib.request.OpenerDirector:
    """A client with its own cookie jar, like one person's browser."""
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


FIRST_USER = new_client()


def call(
    method: str,
    path: str,
    body: object = None,
    upload: tuple[bytes, str] | None = None,
    client: urllib.request.OpenerDirector = FIRST_USER,
) -> tuple[int, Any]:
    """Send one request as one client (the first user unless another is given).

    Args:
        method: HTTP method.
        path: Path under BASE.
        body: JSON body, sent when given.
        upload: A raw body and its content type (for file uploads), as multipart() returns them.
        client: The client whose cookies are sent.

    Returns:
        The status code and the parsed JSON body (the text when it is not JSON, None when empty).
    """
    data: bytes | None = None
    headers: dict[str, str] = {}
    if body is not None:
        data, headers = json.dumps(body).encode(), {"Content-Type": "application/json"}
    if upload is not None:
        data, headers = upload[0], {"Content-Type": upload[1]}
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with client.open(req, timeout=20) as r:
            text = r.read().decode()
            return r.status, (json.loads(text) if text else None)
    except urllib.error.HTTPError as e:
        text = e.read().decode()
        try:
            return e.code, json.loads(text)
        except ValueError:
            return e.code, text


def check(name: str, ok: bool, detail: object = "") -> None:
    """Record and print one PASS or FAIL line (detail is shown only on failure)."""
    results.append((ok, name))
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   -> {detail}"))


def multipart(filename: str, content: bytes, ctype: str) -> tuple[bytes, str]:
    """A one-file multipart/form-data body and its content type header."""
    b = uuid.uuid4().hex
    head = (
        f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: {ctype}\r\n\r\n'
    ).encode()
    return head + content + f"\r\n--{b}--\r\n".encode(), f"multipart/form-data; boundary={b}"


def png_bytes(size: int) -> bytes:
    """A plain square PNG of the given side length."""
    buf = io.BytesIO()
    Image.new("RGB", (size, size), (30, 90, 60)).save(buf, "PNG")
    return buf.getvalue()


PASSWORD = "blue-River-42"


def check_health() -> bool:
    """The server and its database answer; False when the server is down (nothing else can work)."""
    s, b = call("GET", "/health")
    check("server is up", s == 200, f"{s} {b}")
    if s != 200:
        return False
    s, b = call("GET", "/health/db")
    check("server reaches the database", s == 200, f"{s} {b}")
    return True


def check_account() -> None:
    """Sign up, edit the profile, sign out and back in as the first user."""
    email = f"smoke{int(time.time())}@example.com"
    s, b = call("POST", "/api/v1/auth/signup", {"email": email, "password": PASSWORD, "display_name": "Smoke"})
    check("sign up", s == 201, f"{s} {b}")
    s, b = call("GET", "/api/v1/users/me")
    check("signed in after sign up (cookie works)", s == 200 and b and b["email"] == email, f"{s} {b}")
    s, b = call("PATCH", "/api/v1/users/me", {"business_name": "Smoke Shop", "phone": "01700000000", "language": "bn"})
    check("update profile", s == 200, f"{s} {b}")
    s, b = call("POST", "/api/v1/auth/logout")
    check("sign out", s == 204, f"{s} {b}")
    s, _ = call("GET", "/api/v1/users/me")
    check("profile is closed after sign out", s == 401, str(s))
    s, _ = call("POST", "/api/v1/auth/login", {"email": email, "password": "wrong-pass-1"})
    check("wrong password is refused", s == 401, str(s))
    s, b = call("POST", "/api/v1/auth/login", {"email": email, "password": PASSWORD})
    check("sign in", s == 200, f"{s} {b}")
    s, b = call("GET", "/api/v1/users/me")
    ok = s == 200 and b["business_name"] == "Smoke Shop" and b["phone"] == "01700000000" and b["language"] == "bn"
    check("profile changes were saved in the database", ok, f"{s} {b}")


def check_product_photo(product_id: str) -> None:
    """Readiness and photo upload of a saved product: a real PNG is taken, a disguised PDF is refused."""
    s, r = call("GET", f"/api/v1/products/{product_id}/readiness")
    check("readiness report", s == 200, f"{s} {r}")
    s, r = call(
        "POST", f"/api/v1/products/{product_id}/image", upload=multipart("shirt.png", png_bytes(900), "image/png")
    )
    check("upload a product photo", s in (200, 201), f"{s} {r}")
    fake = multipart("fake.png", b"%PDF-1.4 not an image", "image/png")
    s, r = call("POST", f"/api/v1/products/{product_id}/image", upload=fake)
    check("a PDF disguised as a photo is refused", 400 <= s < 500, f"{s} {r}")


def check_catalogue() -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Create a brand and a product as the first user.

    Returns:
        The brand and the product create responses, or None when the brand could not be created.
    """
    s, brand = call("POST", "/api/v1/brands", {"name": "Smoke Brand", "primary_colors": ["#1B4D34"]})
    check("create brand", s == 201, f"{s} {brand}")
    if s != 201:
        return None
    s, p = call(
        "POST",
        "/api/v1/products",
        {
            "brand_id": brand["id"],
            "name": "Classic Panjabi",
            "price": "৳1,299",
            "unit": "0.5kg",
            "key_features": ["Premium cotton"],
        },
    )
    check("create product", s == 201, f"{s} {p}")
    if s == 201:
        check("price ৳1,299 becomes 1299.00", p["price"] in ("1299.00", "1299"), p["price"])
        check("unit 0.5kg becomes 500 g", p["unit"] == "500 g", p["unit"])
        check_product_photo(p["id"])
    s, _ = call("POST", "/api/v1/products", {"brand_id": brand["id"], "name": "X", "price": "12,99"})
    check("ambiguous price 12,99 is refused", s == 422, str(s))
    return brand, p


def check_isolation(brand: dict[str, Any], product: dict[str, Any]) -> None:
    """A second person, in a separate browser, sees none of the first user's brand and product."""
    other = new_client()
    s, _ = call(
        "POST",
        "/api/v1/auth/signup",
        {"email": f"other{int(time.time())}@example.com", "password": PASSWORD, "display_name": "Other"},
        client=other,
    )
    check("second user signs up", s == 201, str(s))
    s, b = call("GET", "/api/v1/brands", client=other)
    check("second user sees no brands", s == 200 and b == [], f"{s} {b}")
    s, _ = call("GET", f"/api/v1/brands/{brand['id']}", client=other)
    check("second user cannot open the first user's brand", s == 404, str(s))
    if product:
        s, _ = call("GET", f"/api/v1/products/{product['id']}", client=other)
        check("second user cannot open the first user's product", s == 404, str(s))


def main() -> None:
    """Run the checks in order; stop early when a later check cannot work."""
    if not check_health():
        return
    check_account()
    created = check_catalogue()
    if created is None:
        return
    check_isolation(*created)
    s, _ = call("GET", "/api/v1/users/me")
    check("first user is still signed in", s == 200, str(s))


def use_utf8_output() -> None:
    """Print in UTF-8 so check names with Bangla text ("৳1,299") cannot crash the script.

    On Windows a pipe or a redirect to a file uses the ANSI code page (cp1252), which has no "৳" (REG-008).
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")


def run() -> int:
    """Run every check, print the summary and return the exit code (1 if anything failed)."""
    use_utf8_output()
    try:
        main()
    except Exception as exc:
        check("script ran without crashing", False, repr(exc))
    failed = [n for ok, n in results if not ok]
    print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run())
