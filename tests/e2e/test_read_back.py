"""The browser reads the words of a finished ad back with the real reader; the server judges them (P6-05)."""

import pytest
from pages import AdPage

CHOICES = {
    "en": {},
    "bn": {
        "language": "bn",
        "headline": "খাঁটি সরিষার তেল",
        "tagline": "বগুড়ার ঘানি থেকে একই সপ্তাহে",
        "cta": "এখনই অর্ডার করুন",
        "description": "ঘানিতে ভাঙা তেল",
    },
}


@pytest.mark.mobile
@pytest.mark.parametrize("language", list(CHOICES))
def test_the_words_of_an_ad_are_read_back(driver, base_url, seller, steps, language):
    account, product = seller
    made = account.post(f"/products/{product['id']}/ads", json=CHOICES[language])
    assert made.status_code == 201, made.text
    ad_id = made.json()["id"]
    page = AdPage(driver, base_url).open(ad_id)
    assert "ocr" not in page.checks()

    page.read_back()
    steps.shot("the words were read back")

    (found,) = [one for one in account.get(f"/ads/{ad_id}/verification").json()["checks"] if one["module"] == "ocr"]
    assert found["result"] == "verified", found
    assert page.checks()["ocr"] == "verified"
    page.approve()

    page.open(ad_id)  # it is checked again, and the same picture need not be read twice
    assert page.checks()["ocr"] == "verified"
