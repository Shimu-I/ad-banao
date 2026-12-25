"""Regression tests for REG-003, REG-005, REG-006 and REG-007 (docs/testing/regression.md; P1-19).

A bug that is still open is marked `xfail(strict=True, raises=..., reason="<task that fixes it>")`: the test fails today
for the reason the row describes, and when the fix lands it passes, strict turns that into an error, and whoever fixes
it removes the mark. `raises` keeps any other error (a broken test) from counting as the expected failure.
"""

from __future__ import annotations

import ctypes
import gc
import io
import os
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError

from tests.support.plugin import use_ai_providers

PHOTO_WIDTH, PHOTO_HEIGHT = 4928, 3264  # 16.1 MP, the REG-003 photo (as scripts/big_photo_check.py)
EDITS = 5
MEMORY_BUDGET = 150 * 1024 * 1024  # REG-003: RSS may grow at most 150 MB over the whole run
AD_LIST_STATEMENTS = 3  # IT-REPO-001
ADS_IN_LIST = 50


# --- helpers ------------------------------------------------------------------------------------------------------


def _png(size: tuple[int, int] = (900, 900), color: tuple[int, int, int] = (10, 120, 60)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, "PNG")
    return out.getvalue()


def _big_jpeg() -> bytes:
    """A photo-like 16 MP JPEG: grain in each channel, so it is several MB like a real phone photo."""
    grain = [Image.effect_noise((PHOTO_WIDTH, PHOTO_HEIGHT), sigma) for sigma in (40, 50, 60)]
    out = io.BytesIO()
    Image.merge("RGB", grain).save(out, "JPEG", quality=55)
    return out.getvalue()


def _signed_up(client, name: str = "rina"):
    response = client.post(
        "/api/v1/auth/signup",
        json={"email": f"{name}@example.com", "password": "blue-River-42", "display_name": name},
    )
    assert response.status_code == 201, response.text
    return client


def _product(client, photo: bytes, content_type: str = "image/png", brand_name: str = "Shonar Gram") -> dict:
    brand = client.post("/api/v1/brands", json={"name": brand_name}).json()
    product = client.post(
        "/api/v1/products",
        json={"brand_id": brand["id"], "name": "Mustard Oil", "price": "285", "unit": "500 g"},
    ).json()
    response = client.post(f"/api/v1/products/{product['id']}/image", files={"file": ("p.jpg", photo, content_type)})
    assert response.status_code == 200, response.text
    return product


@pytest.fixture
def no_ai(app_client, monkeypatch: pytest.MonkeyPatch) -> None:
    """Basic text only: no AI provider is called."""
    use_ai_providers(app_client.app, monkeypatch, [])


def _rss() -> int | None:
    """Resident memory of this process in bytes (Linux and Windows), or None elsewhere."""
    if sys.platform.startswith("linux"):
        resident_pages = int(Path("/proc/self/statm").read_text(encoding="ascii").split()[1])
        return resident_pages * os.sysconf("SC_PAGE_SIZE")
    if sys.platform == "win32":

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        process = ctypes.windll.kernel32.GetCurrentProcess()  # type: ignore[attr-defined]
        ctypes.windll.psapi.GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb)  # type: ignore[attr-defined]
        return int(counters.WorkingSetSize)
    return None


@contextmanager
def _peak_rss_growth() -> Iterator[list[int]]:
    """Sample RSS every 5 ms while the block runs; yields a list that ends up holding the peak growth in bytes."""
    gc.collect()
    baseline = _rss()
    assert baseline is not None
    peak = [baseline]
    done = threading.Event()

    def sample() -> None:
        while not done.wait(0.005):
            peak[0] = max(peak[0], _rss() or 0)

    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    growth: list[int] = []
    try:
        yield growth
    finally:
        done.set()
        sampler.join()
        growth.append(max(peak[0], _rss() or 0) - baseline)


# --- REG-003 ------------------------------------------------------------------------------------------------------


@pytest.mark.tc("REG-003")
@pytest.mark.skipif(_rss() is None, reason="reads RSS on Linux and Windows only")
def test_a_16_megapixel_photo_and_five_edits_stay_within_150_mb(app_client, no_ai):
    client = _signed_up(app_client)
    warm_up = _product(client, _png())  # fonts, templates and imports load before the measurement
    assert client.post(f"/api/v1/products/{warm_up['id']}/ads", json={}).status_code == 201
    photo = _big_jpeg()

    with _peak_rss_growth() as growth:
        product = _product(client, photo, "image/jpeg", brand_name="Rongdhonu")
        ad = client.post(f"/api/v1/products/{product['id']}/ads", json={})
        assert ad.status_code == 201, ad.text
        for number in range(EDITS):
            edit = client.patch(f"/api/v1/ads/{ad.json()['id']}", json={"headline": f"Fresh oil, edit {number}"})
            assert edit.status_code == 200, edit.text

    assert growth[0] < MEMORY_BUDGET, f"RSS grew {growth[0] / 2**20:.0f} MB (limit {MEMORY_BUDGET / 2**20:.0f} MB)"


# --- REG-005 ------------------------------------------------------------------------------------------------------


@pytest.mark.tc("REG-005", "API-QUOTA-001")
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P3-09")
def test_the_ai_background_quota_survives_a_restart(app_client, no_ai, monkeypatch):
    from app.core.config import get_settings
    from app.domain import ai_background
    from app.providers import backgrounds

    monkeypatch.setattr(ai_background, "_used", {}, raising=False)  # start clean; also after P3-09 removes it
    monkeypatch.setattr(backgrounds, "available", lambda settings: True)
    monkeypatch.setattr(backgrounds, "generate", lambda settings, prompt: _png((1024, 1024), (200, 160, 40)))
    client = _signed_up(app_client)
    ad = client.post(f"/api/v1/products/{_product(client, _png())['id']}/ads", json={}).json()
    paint = f"/api/v1/ads/{ad['id']}/ai-background"
    mood = next(iter(ai_background.MOODS))
    for _ in range(get_settings().ai_background_daily_limit):
        assert client.post(paint, json={"mood": mood}).status_code == 200
    assert client.post(paint, json={"mood": mood}).status_code == 429

    monkeypatch.setattr(ai_background, "_used", {}, raising=False)  # a restart: the process memory is gone

    response = client.post(paint, json={"mood": mood})
    assert response.status_code == 429, "the daily limit was forgotten when the process restarted"
    assert "today" in response.json()["error"]["message"]


# --- REG-006 ------------------------------------------------------------------------------------------------------


@pytest.mark.tc("REG-006", "IT-DB-004")
@pytest.mark.xfail(strict=True, raises=pytest.fail.Exception, reason="P3-04")
def test_the_database_refuses_a_second_brand_with_the_same_name(db_session, model_factories):
    owner = model_factories.UserFactory.create_sync()
    model_factories.BrandFactory.create_sync(owner=owner, name="Rongdhonu")

    # Two requests that both passed the check in Python: only the database can stop the second one.
    with pytest.raises(IntegrityError):
        model_factories.BrandFactory.create_sync(owner=owner, name="Rongdhonu")


# --- REG-007 ------------------------------------------------------------------------------------------------------


@pytest.mark.tc("REG-007", "IT-REPO-001")
def test_the_ad_list_needs_at_most_three_statements(db_session, model_factories):
    from app.api.v1.ads import list_ads
    from app.schemas.ads import AdListQuery
    from app.services.ads import AdService
    from app.services.uow import request_units

    owner = model_factories.UserFactory.create_sync()
    brand = model_factories.BrandFactory.create_sync(owner=owner)
    for _ in range(ADS_IN_LIST):  # one product per ad, as a real catalogue has
        model_factories.AdFactory.create_sync(product=model_factories.ProductFactory.create_sync(brand=brand))
    db_session.expunge_all()  # nothing comes from the identity map; the list must load what it shows
    statements: list[str] = []

    def count(*cursor_event: object) -> None:  # (conn, cursor, statement, parameters, context, executemany)
        statement = str(cursor_event[2])
        if not statement.startswith(("SAVEPOINT", "RELEASE SAVEPOINT", "ROLLBACK TO SAVEPOINT")):
            statements.append(statement)  # savepoints belong to the test's rollback harness, not to the list

    event.listen(db_session.bind, "before_cursor_execute", count)
    try:
        # a list reads no files and calls no AI, so storage, providers and settings stay empty
        service = AdService(request_units(db_session), storage=None, providers=[], settings=None)
        ads = list_ads(AdListQuery(limit=ADS_IN_LIST), service, user=owner).items
    finally:
        event.remove(db_session.bind, "before_cursor_execute", count)

    assert len(ads) == ADS_IN_LIST
    assert {ad.product_name for ad in ads}  # the product of every ad was read
    assert len(statements) <= AD_LIST_STATEMENTS, f"{len(statements)} statements for {ADS_IN_LIST} ads (N+1)"
