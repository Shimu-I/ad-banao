"""Regression journeys (docs/testing/regression.md; P1-19).

Open bugs are strict xfails naming the task that fixes them.
"""

import pytest
from pages import CreatePage
from PIL import Image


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


@pytest.mark.tc("REG-047", "UT-IMG-006")
@pytest.mark.usefixtures("user")
def test_a_small_photo_is_refused_or_remarked_and_the_form_stays(driver, base_url, tmp_path, steps):
    tiny, small = tmp_path / "tiny.png", tmp_path / "small.png"
    Image.new("RGB", (300, 300), (190, 120, 40)).save(tiny)
    Image.new("RGB", (400, 400), (190, 120, 40)).save(small)
    create = CreatePage(driver, base_url).open()
    create.fill_product("Shonar Gram", "Mustard Oil", "285", tiny)
    create.click("create-ad")

    refused = create.photo_note()
    steps.shot("the photo is too small")
    assert "too small" in refused
    assert "Send the original photo, not a screenshot" in refused
    assert (create.typed("product-name"), create.typed("product-price")) == ("Mustard Oil", "285")

    create.choose_photo(small)
    create.create_ad()
    assert "blurry" in create.photo_note()
    steps.shot("an ad with a small photo")
