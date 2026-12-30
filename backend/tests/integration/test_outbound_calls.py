"""No storage, mail, DNS or AI call runs while a database transaction is open (P2-15, the P2 exit gate).

The app runs with every outside service switched on and faked at its outermost call. Each fake notes whether any
connection of the engine had a transaction open at that moment, so a route that forgets to end one fails here.
"""

import base64
import io
import json
import re
from dataclasses import dataclass, field

import dns.exception
import dns.resolver
import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import event

from app.core.config import get_settings
from app.db.session import Base
from tests.support.plugin import make_app, shared_engine

PASSWORD = "blue-River-42"
SERVICES = {
    "GMAIL_SCRIPT_URL": f"https://script.google.com/macros/s/{'A' * 40}/exec",
    "GMAIL_SCRIPT_SECRET": "fake-script-secret",
    "GEMINI_API_KEY": "fake",
    "CLOUDFLARE_ACCOUNT_ID": "fake",
    "CLOUDFLARE_API_TOKEN": "fake",
    "EMAIL_DNS_CHECK": "true",
}
AI_COPY = json.dumps(
    {"headline": "Pure taste", "tagline": "Cold pressed", "cta": "Order now", "description": "For daily cooking."}
)


@dataclass
class Outbound:
    """Every outside call so far, with whether a transaction was open, and the mails that were sent."""

    transactions: set[int] = field(default_factory=set)
    calls: list[tuple[str, bool]] = field(default_factory=list)
    mails: list[dict[str, str]] = field(default_factory=list)

    def note(self, kind: str) -> None:
        self.calls.append((kind, bool(self.transactions)))

    def kinds(self) -> set[str]:
        return {kind for kind, _ in self.calls}

    def inside_a_transaction(self) -> list[str]:
        return [kind for kind, was_open in self.calls if was_open]

    def code(self) -> str:
        return re.search(r"\b\d{6}\b", self.mails[-1]["text"]).group()


def png(size=(800, 800), color=(200, 60, 40)):
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, "PNG")
    return out.getvalue()


@pytest.fixture
def outbound(monkeypatch):
    """The recorder, wired to the shared engine's transactions, httpx.post and the DNS resolver."""
    seen = Outbound()

    def begins(connection):
        seen.transactions.add(id(connection))

    def ends(connection):
        seen.transactions.discard(id(connection))

    def post(url, **kwargs):
        request, body = httpx.Request("POST", url), kwargs.get("json") or {}
        if "script.google" in url:
            seen.note("mail")
            seen.mails.append(body)
            return httpx.Response(200, json={"ok": True}, request=request)
        if "steps" in body:
            seen.note("ai background")
            picture = base64.b64encode(png((1024, 1024), (20, 90, 60))).decode()
            return httpx.Response(200, json={"result": {"image": picture}}, request=request)
        seen.note("ai text")
        reply = {
            "choices": [{"message": {"content": AI_COPY}}],
            "candidates": [{"content": {"parts": [{"text": AI_COPY}]}}],
        }
        return httpx.Response(200, json=reply, request=request)

    def resolve(*_args, **_kwargs):
        seen.note("dns")
        raise dns.exception.Timeout

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(dns.resolver.Resolver, "resolve", resolve)
    engine = shared_engine()
    listeners = (("begin", begins), ("commit", ends), ("rollback", ends))
    for name, listener in listeners:
        event.listen(engine, name, listener)
    yield seen
    for name, listener in listeners:
        event.remove(engine, name, listener)


@pytest.fixture
def client(outbound, monkeypatch):
    """A signed-up, confirmed person on an app with every outside service configured."""
    for name, value in SERVICES.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    engine = shared_engine()
    Base.metadata.drop_all(bind=engine)
    app = make_app()
    storage = app.state.resources.storage
    for name in ("put", "get", "exists", "delete", "check"):
        monkeypatch.setattr(storage, name, _noted(outbound, f"storage {name}", getattr(storage, name)))
    with TestClient(app) as test_client:
        started = ok(
            test_client.post(
                "/api/v1/auth/signup", json={"email": "owner@gmail.com", "password": PASSWORD, "display_name": "Owner"}
            )
        )
        code = {"signup_token": started.json()["signup_token"], "code": outbound.code()}
        ok(test_client.post("/api/v1/auth/signup/verify", json=code))
        yield test_client
    Base.metadata.drop_all(bind=engine)
    get_settings.cache_clear()


def _noted(outbound, kind, call):
    def noted(*args, **kwargs):
        outbound.note(kind)
        return call(*args, **kwargs)

    return noted


def ok(response):
    assert response.is_success, response.text
    return response


def picture(name="photo.png", **kwargs):
    return {"file": (name, png(**kwargs), "image/png")}


def make_ad(client):
    """A brand with a logo, a product with a photo and one ad; returns the ad's address."""
    brand = ok(client.post("/api/v1/brands", json={"name": "Shonar"})).json()["id"]
    ok(client.post(f"/api/v1/brands/{brand}/logo", files=picture(size=(300, 300))))
    facts = {"brand_id": brand, "name": "Mustard Oil", "price": "285", "key_features": ["cold pressed"]}
    product = ok(client.post("/api/v1/products", json=facts)).json()["id"]
    ok(client.post(f"/api/v1/products/{product}/image", files=picture()))
    return f"/api/v1/ads/{ok(client.post(f'/api/v1/products/{product}/ads', json={})).json()['id']}"


@pytest.mark.tc("REG-032")
def test_a_profile_photo_is_stored_with_no_transaction_open(client, outbound):
    outbound.calls.clear()

    ok(client.post("/api/v1/users/me/avatar", files=picture(size=(300, 300))))

    assert outbound.kinds() == {"storage exists", "storage put"}
    assert outbound.inside_a_transaction() == []


@pytest.mark.tc("REG-032")
def test_a_backup_is_restored_with_no_transaction_open_while_pictures_are_stored(client, outbound):
    make_ad(client)
    backup = ok(client.get("/api/v1/users/me/export")).content
    outbound.calls.clear()

    counts = ok(client.post("/api/v1/users/me/import", files={"file": ("b.zip", backup, "application/zip")})).json()

    assert counts == {"brands": 1, "products": 1, "ads": 1}
    assert "storage exists" in outbound.kinds()
    assert outbound.inside_a_transaction() == []


@pytest.mark.tc("REG-033")
def test_a_backup_is_built_with_no_transaction_open_while_pictures_are_read(client, outbound):
    make_ad(client)
    outbound.calls.clear()

    ok(client.get("/api/v1/users/me/export"))

    assert outbound.kinds() == {"storage get"}
    assert outbound.inside_a_transaction() == []


@pytest.mark.tc("REG-034")
def test_a_deleted_accounts_pictures_are_removed_with_no_transaction_open(client, outbound):
    make_ad(client)
    outbound.calls.clear()

    ok(client.post("/api/v1/users/me/delete", json={"password": PASSWORD}))

    assert outbound.kinds() == {"storage delete"}
    assert outbound.inside_a_transaction() == []


@pytest.mark.tc("IT-UOW-002")
def test_sign_up_brand_product_and_ad_routes_call_out_with_no_transaction_open(client, outbound):
    ad = make_ad(client)
    mood = ok(client.get("/api/v1/ai/backgrounds")).json()["moods"][0]["key"]
    ok(client.patch(ad, json={"headline": "Fresh oil"}))
    ok(client.post(f"{ad}/rewrite", json={"field": "headline"}))
    ok(client.post(f"{ad}/ai-background", json={"mood": mood}))
    ok(client.post(f"{ad}/verify"))
    ok(client.post(f"{ad}/approve"))
    for address in (f"{ad}/image", f"{ad}/background", f"{ad}/download", "/health/ready"):
        ok(client.get(address))
    ok(client.post("/api/v1/auth/password/forgot", json={"email": "owner@gmail.com"}))

    assert outbound.kinds() >= {"dns", "mail", "ai text", "ai background", "storage put", "storage get"}
    assert "storage check" in outbound.kinds()
    assert outbound.inside_a_transaction() == []


@pytest.mark.tc("REG-034")
def test_a_picture_another_account_uses_survives_the_deletion(client, outbound):
    ok(client.post("/api/v1/users/me/avatar", files=picture(size=(300, 300))))
    other = TestClient(client.app)
    sign_up = {"email": "other@gmail.com", "password": PASSWORD, "display_name": "Other"}
    token = ok(other.post("/api/v1/auth/signup", json=sign_up)).json()["signup_token"]
    ok(other.post("/api/v1/auth/signup/verify", json={"signup_token": token, "code": outbound.code()}))
    ok(other.post("/api/v1/users/me/avatar", files=picture(size=(300, 300))))

    ok(client.post("/api/v1/users/me/delete", json={"password": PASSWORD}))

    ok(other.get("/api/v1/users/me/avatar"))
    assert "storage delete" not in outbound.kinds()
