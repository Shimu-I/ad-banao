"""A problem is repaired with the Fix button on the scorecard (E2E-AD-008)."""

import pytest
from pages import AdPage

FAINT = {"button": {"fill": "#1d4a37", "color": "#1d4a37"}}


@pytest.mark.tc("E2E-AD-008")
@pytest.mark.mobile
def test_low_contrast_is_fixed_on_the_scorecard(driver, base_url, seller, steps):
    account, product = seller
    brief = account.post("/briefs", json={"product_id": product["id"], "goal": "sell_now"}).json()
    made = account.post(f"/briefs/{brief['id']}/variants")
    assert made.status_code == 201, made.text
    picked = account.post(f"/designs/{made.json()['id']}/variants/1/pick")
    assert picked.status_code in {200, 201}, picked.text
    ad_id = picked.json()["id"]
    changed = account.patch(f"/ads/{ad_id}", json={"layout": FAINT})
    assert changed.status_code == 200, changed.text

    page = AdPage(driver, base_url).open(ad_id)
    page.wait_status("needs_fix")
    assert page.levels()["text_contrast"] == "stop"
    assert not page.is_enabled("approve")
    steps.shot("nobody can read the button")

    page.fix("text_contrast")
    assert page.levels()["text_contrast"] == "passed"
    page.wait_status("verified")
    page.wait_versions(3, 2, 1)
    assert page.status() != "approved"  # a person still decides
    page.wait_pictures()
    steps.shot("repaired as a new version")

    page.approve()
    steps.shot("approved")
