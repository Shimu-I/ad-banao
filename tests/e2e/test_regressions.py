"""Regression journeys (docs/testing/regression.md; P1-19).

Open bugs are strict xfails naming the task that fixes them.
"""

import pytest
from pages import CreatePage


@pytest.mark.tc("REG-004", "UT-FMT-004")
@pytest.mark.usefixtures("user")
def test_the_post_text_writes_the_price_as_the_ad_does(driver, base_url, photo, steps):
    create = CreatePage(driver, base_url).open()
    create.fill_product("Shonar Gram", "Mustard Oil", "1000", photo)
    create.create_ad()
    steps.shot("ad created for 1000 taka")

    post = create.post_text()
    steps.shot("post text")

    assert "৳1,000" in post, f"the ad says ৳1,000; the post text says: {post!r}"
    assert "৳1000" not in post


@pytest.mark.tc("REG-045")
def test_a_hidden_added_text_is_there_after_a_reload(driver, base_url, seller, steps):
    account, product = seller
    ad = account.post(f"/products/{product['id']}/ads", json={}).json()
    added = {"id": "a1", "text": "Free delivery", "x": 55, "y": 85, "w": 30, "fs": 3}
    shown = account.patch(f"/ads/{ad['id']}", json={"layout": {"extras": [added]}})
    assert shown.status_code == 200, shown.text
    create = CreatePage(driver, base_url).open(ad["id"])
    create.wait_check_result("issue_found")  # the product details do not say that delivery is free
    steps.shot("the added text on the ad")

    create.switch_piece("ex_a1")
    create.wait_enabled("approve")  # saved, and checked again without the text
    steps.shot("the text is hidden")
    create.open(ad["id"])
    assert not create.has_piece("ex_a1")
    steps.shot("still hidden after a reload")

    create.switch_piece("ex_a1")
    assert create.piece_text("ex_a1") == "Free delivery"
    create.wait_check_result("issue_found")
    steps.shot("shown again")
    assert account.get(f"/ads/{ad['id']}").json()["layout"]["extras"] == [added]
