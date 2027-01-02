"""The gallery and the page of one ad: filter, approve, download, share, go back to an earlier version (P4-09)."""

import hashlib

import pytest
from pages import AdPage, CreatePage, DashboardPage
from selenium.webdriver.support.ui import WebDriverWait

SIDEWAYS = "return document.documentElement.scrollWidth - document.documentElement.clientWidth"


def _saved_ad(account, product) -> int:
    response = account.post(f"/products/{product['id']}/ads", json={})
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def _files(driver, folder, count: int):
    def arrived(_: object):
        files = list(folder.glob("*.png"))
        return files if len(files) == count and not list(folder.glob("*.crdownload")) else False

    return WebDriverWait(driver, 30, poll_frequency=0.3).until(arrived)


@pytest.mark.tc("E2E-AD-009")
@pytest.mark.mobile
def test_approve_download_and_share_from_the_gallery(driver, base_url, seller, steps, download_dir):
    account, product = seller
    _saved_ad(account, product)
    ad_id = _saved_ad(account, product)
    dashboard = DashboardPage(driver, base_url).open().wait_loaded()
    dashboard.wait_cards(2)
    steps.shot("gallery")
    dashboard.click("ad-card")  # the newest is first
    page = AdPage(driver, base_url).wait_checked()
    assert driver.current_url.endswith(f"/ads/{ad_id}")
    page.wait_status("verified")
    assert page.checks() == dict.fromkeys(("price", "claims", "brand", "integrity", "quality"), "verified")
    assert not page.is_enabled("download")
    assert not page.is_enabled("share")
    page.wait_pictures()
    steps.shot("ad checked")
    assert driver.execute_script(SIDEWAYS) <= 1

    page.approve()
    steps.shot("ad approved")
    page.click("download")
    (picture,) = _files(driver, download_dir, 1)
    approved = account.get(f"/ads/{ad_id}/download")
    assert approved.status_code == 200, approved.text
    assert hashlib.sha256(picture.read_bytes()).hexdigest() == hashlib.sha256(approved.content).hexdigest()
    driver.execute_script("delete Navigator.prototype.canShare")  # a browser without a share window
    page.click("share")
    _files(driver, download_dir, 2)
    steps.shot("ad shared as a file")

    page.click("back-to-ads")
    dashboard.wait_loaded().filter("approved")
    dashboard.wait_cards(1)
    steps.shot("approved ads")
    dashboard.filter("draft")
    dashboard.wait_cards(1)
    assert driver.execute_script(SIDEWAYS) <= 1
    driver.back()
    dashboard.wait_filter("approved")  # the filter is part of the address


@pytest.mark.tc("E2E-AD-009")
@pytest.mark.mobile
def test_an_edit_and_going_back_both_need_a_new_approval(driver, base_url, seller, steps):
    account, product = seller
    page = AdPage(driver, base_url).open(_saved_ad(account, product))
    page.approve()

    page.edit()
    create = CreatePage(driver, base_url)
    create.dismiss_guide()
    create.wait_check_result("verified")
    create.edit_tagline("Changed after approval")
    create.wait_saved()
    steps.shot("edited")
    page.open(create.ad_id())
    page.wait_versions(2, 1)
    assert page.status() != "approved"
    assert not page.is_enabled("download")
    page.wait_pictures()
    steps.shot("approval belongs to version 1")

    page.go_back_to(1)
    page.wait_versions(3, 2, 1)
    page.wait_checked()
    page.wait_status("verified")  # the same picture as the approved version, but not approved
    assert not page.is_enabled("download")
    steps.shot("version 1 is back as version 3")
