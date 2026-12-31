"""A photo loses its background in the browser, with the real model, and gets it back."""

import io

import pytest
from pages import CreatePage
from PIL import Image


def _picture(account, path: str) -> Image.Image:
    answer = account.get(path)
    assert answer.status_code == 200, answer.text
    return Image.open(io.BytesIO(answer.content)).convert("RGBA")


@pytest.mark.mobile
def test_an_ad_without_the_background_of_the_photo(driver, base_url, seller, steps):
    account, product = seller
    made = account.post(f"/products/{product['id']}/ads", json={})
    assert made.status_code == 201, made.text
    ad_id = made.json()["id"]
    before = account.get(f"/products/{product['id']}/photo").content
    page = CreatePage(driver, base_url).open(ad_id)
    page.wait_check_result("verified")

    page.remove_background()
    steps.shot("the photo without its background")
    page.keep_cutout()
    page.wait_saved()
    page.wait_enabled("approve")  # the changed ad was checked again
    page.wait_check_result("verified")
    steps.shot("the ad without the background")

    cutout, photo = _picture(account, f"/products/{product['id']}/cutout"), Image.open(io.BytesIO(before))
    width, height = cutout.size
    assert cutout.getpixel((width // 20, height // 2))[3] == 0, "the background is gone"
    middle = (width // 2, height * 3 // 4)
    assert cutout.getpixel(middle)[3] > 250, "the product is there"
    original = photo.convert("RGB").resize(cutout.size).getpixel(middle)
    assert max(abs(a - b) for a, b in zip(cutout.getpixel(middle), original, strict=False)) < 12
    assert account.get(f"/products/{product['id']}/photo").content == before, "the photo is as it was"
    assert account.get(f"/ads/{ad_id}").json()["cutout"] is True

    page.click("undo-cutout")
    page.wait_saved()
    page.wait_enabled("approve")  # the changed ad was checked again
    page.wait_check_result("verified")
    steps.shot("the ad with the photo as it was")
    assert account.get(f"/ads/{ad_id}").json()["cutout"] is False
