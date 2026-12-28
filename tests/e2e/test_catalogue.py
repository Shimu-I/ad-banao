"""Brands and products: make, rename, archive and restore them on their own pages (E2E-CAT-001)."""

import pytest
from pages import CollectionPage, DashboardPage

FOCUS_IN_DIALOG = "return !!document.activeElement.closest('dialog[open]')"
FOCUSED = "return document.activeElement.dataset.testid || ''"
PICTURES_DRAWN = """
const pictures = [...document.querySelectorAll('[data-testid="record-card"] img')];
return pictures.length > 0 && pictures.every(p => p.complete && p.naturalWidth > 0);
"""
NO_SIDEWAYS_SCROLL = "return document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1"


def _rename_archive_restore(page: CollectionPage, steps, kind: str, old: str, new: str) -> None:
    page.start_edit(old)
    page.type("field-name", new)
    page.save()
    page.wait_names(new)
    steps.shot(f"{kind} renamed")

    page.archive(new)
    page.wait_names()  # archived records are hidden by default
    steps.shot(f"{kind} archived")
    page.driver.refresh()
    page.toggle_archived()
    page.wait_names(new)
    steps.shot(f"archived {kind} shown")
    page.restore(new)
    page.wait().until(lambda d: page.all("record-archive"))
    page.driver.refresh()
    page.wait_names(new)  # listed again without asking for archived ones
    steps.shot(f"{kind} restored")


@pytest.mark.tc("E2E-CAT-001")
@pytest.mark.mobile
@pytest.mark.usefixtures("user")
def test_brand_and_product_management(driver, base_url, photo, steps):
    dashboard = DashboardPage(driver, base_url).open()
    dashboard.show_tab("brands")
    dashboard.click("manage-brands")
    page = CollectionPage(driver, base_url)

    page.start_new()
    steps.shot("empty brand form")
    assert driver.execute_script(FOCUS_IN_DIALOG)
    page.type("field-name", "Shonar Gram")
    page.choose_picture(photo)
    page.save()
    page.wait_names("Shonar Gram")
    page.wait().until(lambda d: d.execute_script(PICTURES_DRAWN))
    steps.shot("brand created")
    _rename_archive_restore(page, steps, "brand", "Shonar Gram", "Shonar Bari")

    page.open("products")
    page.start_new()
    page.type("field-name", "Mustard oil")  # the only brand is already chosen
    page.type("field-price", "1,285")
    page.choose_picture(photo)
    steps.shot("product form filled in")
    page.save()
    page.wait_names("Mustard oil")
    page.wait().until(lambda d: d.execute_script(PICTURES_DRAWN))
    assert "1,285" in page.text_of("record-card")
    assert "Shonar Bari" in page.text_of("record-card")
    assert driver.execute_script(NO_SIDEWAYS_SCROLL)
    steps.shot("product created")
    _rename_archive_restore(page, steps, "product", "Mustard oil", "Pure mustard oil")

    page.start_edit("Pure mustard oil")
    page.click("form-cancel")
    page.wait().until(lambda d: d.execute_script(FOCUSED) == "record-edit")  # back where the person was
