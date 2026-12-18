"""Regression journeys (docs/testing/regression.md; P1-19).

Open bugs are strict xfails naming the task that fixes them.
"""

import pytest
from pages import CreatePage


@pytest.mark.tc("REG-004", "UT-FMT-004")
@pytest.mark.usefixtures("user")
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="P5-12")
def test_the_post_text_writes_the_price_as_the_ad_does(driver, base_url, photo, steps):
    create = CreatePage(driver, base_url).open()
    create.fill_product("Shonar Gram", "Mustard Oil", "1000", photo)
    create.create_ad()
    steps.shot("ad created for 1000 taka")

    post = create.post_text()
    steps.shot("post text")

    assert "৳1,000" in post, f"the ad says ৳1,000; the post text says: {post!r}"
    assert "৳1000" not in post
