"""From a brief to an ad: three suggestions with their reasons, one of them picked (E2E-AD-007)."""

import pytest
from pages import AdPage, CollectionPage, VariantsPage


@pytest.mark.tc("E2E-AD-007")
@pytest.mark.mobile
def test_brief_to_three_variants(driver, base_url, seller, steps):
    account, product = seller
    briefs, page = CollectionPage(driver, base_url).open("briefs"), VariantsPage(driver, base_url)
    briefs.start_new()
    page.type("field-original_price", "320")
    page.choose("goal", "Offer or sale")
    page.choose("buyers", "Family shoppers")
    page.choose("language", "English")
    steps.shot("brief filled in")
    briefs.save()
    briefs.wait_names(product["name"])
    page.click("brief-ads")

    page.visible("make-variants")
    steps.shot("nothing suggested yet")
    page.make()
    steps.shot("three suggestions")

    reasons = page.reasons()
    assert len(reasons) == 3
    assert all(len(one) >= 3 and all(one) for one in reasons)
    headline = page.headline(2)
    ad_id = page.pick(2)
    ad = AdPage(driver, base_url).wait_checked()
    ad.wait_versions(1)
    steps.shot("the picked ad")
    saved = account.get(f"/ads/{ad_id}").json()
    assert (saved["headline"], saved["approved"]) == (headline, False)
    assert set(ad.checks().values()) == {"verified"}

    ad.edit()
    page.visible("piece-badge")
    steps.shot("the picked ad in the editor")
