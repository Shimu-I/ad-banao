"""Talk to the stack's API directly, for test setup and checks the browser cannot make.

Journeys run in the browser; setting up a signed-in, verified user through the API keeps each test about its own case.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

PASSWORD = "blue-River-42"
SESSION_COOKIE = "adbanao_session"


def new_email(prefix: str = "e2e") -> str:
    """A fresh address on the reserved test domain."""
    return f"{prefix}+{uuid.uuid4().hex[:12]}@adbanao.test"


@dataclass
class Account:
    """A user of the stack and an HTTP client signed in as them."""

    email: str
    password: str
    client: httpx.Client

    @property
    def session(self) -> str:
        """The session cookie value, to hand to the browser."""
        return self.client.cookies[SESSION_COOKIE]

    def get(self, path: str, **kwargs: Any) -> httpx.Response:
        """GET an API path as this user."""
        return self.client.get(f"/api/v1{path}", **kwargs)

    def post(self, path: str, **kwargs: Any) -> httpx.Response:
        """POST to an API path as this user."""
        return self.client.post(f"/api/v1{path}", **kwargs)

    def patch(self, path: str, **kwargs: Any) -> httpx.Response:
        """PATCH an API path as this user."""
        return self.client.patch(f"/api/v1{path}", **kwargs)


class Stack:
    """The API of the stack under test (compose.test.yml's Selenium stack, or a live server)."""

    def __init__(self, base_url: str) -> None:
        """Remember where the stack answers."""
        self.base_url = base_url
        self._clients: list[httpx.Client] = []

    def client(self) -> httpx.Client:
        """A new client with its own cookies; closed by close()."""
        client = httpx.Client(base_url=self.base_url, timeout=60)

        def send_csrf_token(request: httpx.Request) -> None:
            # Like the web app (P2-12): repeat the csrf_token cookie in X-CSRF-Token on requests that change something.
            token = client.cookies.get("csrf_token")
            if token and request.method not in ("GET", "HEAD", "OPTIONS"):
                request.headers.setdefault("X-CSRF-Token", token)

        client.event_hooks["request"] = [send_csrf_token]
        self._clients.append(client)
        return client

    def close(self) -> None:
        """Close every client this object made."""
        for client in self._clients:
            client.close()

    def latest_code(self, email: str) -> str:
        """The 6-digit code in the newest email to this address (mail sink, APP_ENV=test only)."""
        response = httpx.get(f"{self.base_url}/test/mail/latest", params={"to": email}, timeout=30)
        assert response.status_code == 200, f"no email for {email} in the mail sink: {response.status_code}"
        match = re.search(r"\b(\d{6})\b", response.json()["text"])
        assert match, "the email has no 6-digit code"
        return match.group(1)

    def latest_link(self, email: str, route: str) -> str:
        """The path of the link containing `route` in the newest email to this address (mail sink, APP_ENV=test)."""
        response = httpx.get(f"{self.base_url}/test/mail/latest", params={"to": email}, timeout=30)
        assert response.status_code == 200, f"no email for {email} in the mail sink: {response.status_code}"
        match = re.search(rf"https?://[^/\s]+(/\S*{route}\S*)", response.json()["text"])
        assert match, f"the email has no {route} link"
        return match.group(1)

    def _finish_sign_up(self, client: httpx.Client, address: str, token: str) -> httpx.Response:
        """Type the emailed code for a sign-up that is waiting for it: creates the account and signs the client in."""
        return client.post(
            "/api/v1/auth/signup/verify", json={"signup_token": token, "code": self.latest_code(address)}
        )

    def sign_up(self, email: str | None = None, name: str | None = None, *, verify: bool = True) -> Account:
        """Create an account; with verify, confirm its email with the code from the mail sink."""
        address = email or new_email()
        client = self.client()
        body = {"email": address, "password": PASSWORD, "display_name": name or address.split("@")[0]}
        response = client.post("/api/v1/auth/signup", json=body)
        if response.status_code == 202:  # email is on: the account exists only after the emailed code is typed
            response = self._finish_sign_up(client, address, response.json()["signup_token"])
        assert response.status_code == 201, response.text
        account = Account(address, PASSWORD, client)
        if verify and response.json().get("needs_email_verification"):
            confirmed = account.post("/auth/email/verify", json={"code": self.latest_code(address)})
            assert confirmed.status_code == 200, confirmed.text
        return account

    def ensure_account(self, email: str, name: str) -> Account:
        """Sign up, or sign in when the address already has an account (a stack reused across runs); verified."""
        client = self.client()
        body = {"email": email, "password": PASSWORD, "display_name": name}
        response = client.post("/api/v1/auth/signup", json=body)
        if response.status_code == 202:
            response = self._finish_sign_up(client, email, response.json()["signup_token"])
        if response.status_code == 409:
            response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
        assert response.status_code in (200, 201), response.text
        account = Account(email, PASSWORD, client)
        if response.json().get("needs_email_verification"):
            confirmed = account.post("/auth/email/verify", json={"code": self.latest_code(email)})
            assert confirmed.status_code == 200, confirmed.text
        return account

    def seller(
        self, *, product_name: str = "Mustard Oil", price: int = 285, photo: Path
    ) -> tuple[Account, dict[str, Any]]:
        """A verified user with a brand and a product with a photo; returns the account and the product."""
        account = self.sign_up()
        brand = account.post("/brands", json={"name": f"Shonar Gram {uuid.uuid4().hex[:4]}"})
        assert brand.status_code == 201, brand.text
        product = account.post("/products", json={"brand_id": brand.json()["id"], "name": product_name, "price": price})
        assert product.status_code == 201, product.text
        with photo.open("rb") as file:
            upload = account.post(
                f"/products/{product.json()['id']}/image", files={"file": (photo.name, file, "image/jpeg")}
            )
        assert upload.status_code == 200, upload.text
        return account, product.json()
