"""The ad journeys: first ad, editing on the ad, verify-approve-download, edits cancel approval, price change
(E2E-AD-001..006), and an ad in Bangla.
"""

import hashlib
import io

import httpx
import pytest
from pages import CreatePage
from PIL import Image
from selenium.webdriver.support.ui import WebDriverWait
from support.stack import SESSION_COOKIE

from tests.support.ocr import READABLE, likeness, needs_tesseract

RECORD_CREATED_AD = """
const realFetch = window.fetch;
window.fetch = (input, init) => realFetch(input, init).then(r => {
  const readsAd = (!init || !init.method || init.method === 'GET') && /\\/ads\\/\\d+$/.test(String(input));
  if (readsAd && r.ok) r.clone().json().then(a => { window.__createdAd ??= a; });
  return r;
});
"""


def _first_ad(driver, base_url, photo, steps) -> CreatePage:
    create = CreatePage(driver, base_url).open()
    driver.execute_script(RECORD_CREATED_AD)  # keeps the ad its job made, as first read, before the page checks it
    steps.shot("create page")
    create.fill_product("Shonar Gram", "Mustard Oil", "285", photo)
    steps.shot("product filled in")
    create.create_ad()
    steps.shot("ad created")
    return create


def _saved_ad(account, product) -> int:
    response = account.post(f"/products/{product['id']}/ads", json={})
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def _download_bytes(driver, base_url, ad_id) -> bytes:
    """GET /ads/{id}/download with the browser's own session cookie."""
    session = next(c["value"] for c in driver.get_cookies() if c["name"] == SESSION_COOKIE)
    response = httpx.get(f"{base_url}/api/v1/ads/{ad_id}/download", cookies={SESSION_COOKIE: session}, timeout=30)
    assert response.status_code == 200, response.text
    return response.content


@pytest.mark.tc("E2E-AD-001")
@pytest.mark.mobile
def test_first_ad(driver, base_url, user, photo, steps):
    create = _first_ad(driver, base_url, photo, steps)

    assert create.visible("ad-canvas").is_displayed()
    assert "written by AI" in create.ai_note()
    created = WebDriverWait(driver, 10).until(lambda d: d.execute_script("return window.__createdAd"))
    assert created["status"] == "draft"
    create.wait_check_result("verified")
    assert not create.is_enabled("download")  # checked is not approved
    steps.shot("ad with AI text")


@pytest.mark.tc("E2E-AD-002")
def test_edits_on_the_ad_are_kept(driver, base_url, seller, steps):
    account, product = seller
    create = CreatePage(driver, base_url).open(_saved_ad(account, product))
    steps.shot("saved ad opened")
    start_template = create.chosen_template()
    other_template = 1 if start_template != 1 else 2

    create.type_on_ad("headline", "Pure taste of home")
    steps.shot("headline typed on the ad")
    before = create.piece_position("price")
    create.drag("price", -60, -40)
    moved = create.piece_position("price")
    steps.shot("price dragged")
    create.choose_template(other_template)
    steps.shot("template changed")
    create.undo()
    create.wait().until(lambda d: create.chosen_template() == start_template)
    steps.shot("undo")
    create.redo()
    create.wait().until(lambda d: create.chosen_template() == other_template)
    steps.shot("redo")
    create.wait_saved()
    steps.shot("saved")

    assert moved != before
    driver.refresh()
    create.dismiss_guide()
    create.wait(60).until(lambda d: create.piece_text("headline") == "Pure taste of home")
    steps.shot("reloaded")
    assert create.chosen_template() == other_template
    assert create.piece_position("price") == pytest.approx(moved, abs=0.5)


@pytest.mark.tc("E2E-AD-003")
@pytest.mark.mobile
@pytest.mark.usefixtures("user")
def test_verify_approve_download(driver, base_url, photo, steps, download_dir):
    create = _first_ad(driver, base_url, photo, steps)
    create.wait_check_result("verified")
    checks = create.checks()
    assert checks
    assert all(result == "verified" for _, result in checks)
    steps.shot("checks verified")
    create.wait_enabled("approve")
    assert not create.is_enabled("download")  # Download only after approval

    create.approve()
    steps.shot("approved")
    create.download()
    files = WebDriverWait(driver, 30, poll_frequency=0.3).until(
        lambda d: list(download_dir.glob("*.png")) if not list(download_dir.glob("*.crdownload")) else False
    )
    data = files[0].read_bytes()
    steps.shot("downloaded")

    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert len(data) > 10_000
    assert (
        hashlib.sha256(data).hexdigest()
        == hashlib.sha256(_download_bytes(driver, base_url, create.ad_id())).hexdigest()
    )


@pytest.mark.tc("E2E-AD-004")
@pytest.mark.mobile
def test_edit_cancels_approval(driver, base_url, user, photo, steps):
    create = _first_ad(driver, base_url, photo, steps)
    create.wait_check_result("verified")
    create.approve()
    steps.shot("approved")

    create.edit_tagline("Changed after approval")

    assert "Approval cancelled" in create.wait_toast("Approval cancelled")
    steps.shot("approval cancelled")
    assert not create.is_enabled("download")
    assert create.present("approve").text != "Approved"


@pytest.mark.tc("E2E-AD-005", "REG-016")
@pytest.mark.mobile
def test_a_price_change_is_found_by_the_checks(driver, base_url, seller, steps):
    account, product = seller
    ad_id = _saved_ad(account, product)
    create = CreatePage(driver, base_url).open(ad_id)
    create.wait_check_result("verified")
    steps.shot("ad verified at 285")
    changed = account.patch(f"/products/{product['id']}", json={"price": "300"})
    assert changed.status_code == 200, changed.text

    create.open(ad_id)
    create.wait_check_result("issue_found", timeout=60)
    steps.shot("checks after the price change")

    results = dict(create.checks())
    assert results["price"] == "issue_found"
    price_row = create.check_text("price")
    assert "300" in price_row
    assert "Create the ad again" in price_row  # the suggestion


@needs_tesseract
@pytest.mark.tc("E2E-AD-006")
def test_a_bangla_ad_has_readable_bangla_on_the_picture(driver, base_url, user, photo, steps):
    name = "বিশুদ্ধ সরিষার তেল"
    create = CreatePage(driver, base_url).open()
    create.fill_product("Shonar Gram", name, "285", photo)
    create.choose_language("bn")
    steps.shot("product in Bangla")
    create.create_ad()
    create.wait_check_result("verified")
    steps.shot("Bangla ad")
    assert "empty boxes" not in create.visible_text()
    create.approve()

    picture = Image.open(io.BytesIO(_download_bytes(driver, base_url, create.ad_id()))).convert("RGB")

    headline = create.piece_text("headline")
    assert headline == name
    width, height = picture.size
    left, top = create.piece_position("headline")
    _, below = create.piece_position("tagline")
    box = (left / 100 * width - 10, top / 100 * height - 10, width, below / 100 * height)
    assert likeness(picture.crop(tuple(map(round, box))), headline) >= READABLE
