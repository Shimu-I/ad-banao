"""Checks on a saved ad, using only what we can really test today.

Each check says one of three things: verified, issue found, or cannot verify. Nothing here is a guess:
- price: the price on the ad is the product's price now (and the unit matches).
- claims: the words add no number, price, currency, contact or risky claim that the product details do not support.
- brand: the brand name on the ad, and the contact when it shows one, are those of the brand now.
- integrity: the ad is drawn from the product's own photo, and that photo is still stored unchanged
  and can be read (otherwise the ad shows a drawn stand-in).
Reading the words back out of the finished picture (OCR) is not built yet, so it is not listed and not claimed.
Pure logic: no database or web imports.
"""

from dataclasses import dataclass, field, replace
from typing import Any

from app.domain.ads import contact_line, cutout_of
from app.domain.catalog import Language
from app.domain.grounding import check_generated_text, facts_from_product
from app.domain.money import format_price
from app.domain.records import BrandRecord, ProductRecord

VERIFIED, ISSUE, CANNOT = "verified", "issue_found", "cannot_verify"


@dataclass(frozen=True)
class Outcome:
    """One check result: module, result, severity, message, suggestion and evidence."""

    module: str  # price, claims, brand, integrity
    result: str  # verified, issue_found, cannot_verify
    severity: str | None  # critical, warning, or None when verified
    message: str
    suggestion: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)


def _facts_on_ad(product: ProductRecord, language: str) -> dict[str, str]:
    """The prices and the unit as an ad in this language shows them; empty where the product has none."""
    amounts = {"price": product.price, "original_price": product.original_price}
    prices = {
        key: format_price(amount, product.currency, language) if amount else "" for key, amount in amounts.items()
    }
    return {**prices, "unit": product.unit or ""}


def _price(scene: dict[str, Any], product: ProductRecord) -> Outcome:
    if product.price is None:
        return Outcome(
            "price", CANNOT, None, "The product has no price to compare with.", "Add the price to the product."
        )
    language = scene.get("language") or Language.EN
    now = _facts_on_ad(product, language)
    english = _facts_on_ad(product, Language.EN)  # Bangla ads had English digits before P5-12
    shown = {key: scene.get(key, "") for key in now}
    wrong = {
        key: {"on_ad": shown[key], "product": now[key]} for key in now if shown[key] not in (now[key], english[key])
    }
    if wrong:
        parts = ", ".join(
            f"{k.replace('_', ' ')}: ad shows {v['on_ad'] or 'nothing'}, product has {v['product'] or 'nothing'}"
            for k, v in wrong.items()
        )
        return Outcome(
            "price",
            ISSUE,
            "critical",
            f"The ad no longer matches the product ({parts}).",
            "Create the ad again so it uses the current details.",
            wrong,
        )
    return Outcome("price", VERIFIED, None, f"Price {now['price']} matches the product.")


def _extra_texts(scene: dict[str, Any]) -> dict[str, str]:
    """The lines the user added to the picture (layout extras), named "extra text 1", "extra text 2", ...

    A hidden one is not on the ad and is left out. Showing it is an edit, so the new version is checked with it.
    """
    layout = scene.get("layout")
    extras = layout.get("extras") if isinstance(layout, dict) else None
    if not isinstance(extras, list):
        return {}
    return {
        f"extra text {number}": extra["text"]
        for number, extra in enumerate((one for one in extras if isinstance(one, dict)), start=1)
        if isinstance(extra.get("text"), str) and extra.get("hidden") is not True
    }


def _claims(scene: dict[str, Any], product: ProductRecord, brand: BrandRecord) -> list[Outcome]:
    texts = {name: scene.get(name, "") for name in ("headline", "tagline", "cta", "description", "badge", "contact")}
    texts.update(_extra_texts(scene))  # REG-025: words drawn on the picture are checked like the headline
    issues = check_generated_text(texts, replace(facts_from_product(product, brand), offer=scene.get("offer", "")))
    if not issues:
        return [
            Outcome(
                "claims",
                VERIFIED,
                None,
                "The words add no numbers, claims or contact details beyond the product details.",
            )
        ]
    return [
        Outcome(
            "claims",
            ISSUE,
            "critical" if i.code in ("invented_number", "wrong_currency") else "warning",
            i.message,
            f"Change or remove {i.found!r}, or add it to the product's allowed claims if it is true.",
            {"code": i.code, "field": i.field, "found": i.found},
        )
        for i in issues
    ]


def _brand(scene: dict[str, Any], brand: BrandRecord) -> Outcome:
    if scene.get("brand_name") != brand.name:
        return Outcome(
            "brand",
            ISSUE,
            "warning",
            f"The ad says {scene.get('brand_name')!r} but the brand is now {brand.name!r}.",
            "Create the ad again.",
        )
    contact = scene.get("contact")
    if contact and contact != contact_line(brand):
        return Outcome(
            "brand",
            ISSUE,
            "warning",
            f"The ad says {contact!r}, which is not how the brand is reached now.",
            "Hide the contact, or create the ad again.",
        )
    return Outcome("brand", VERIFIED, None, f"Brand name {brand.name!r} matches.")


def _integrity(
    scene: dict[str, Any], product: ProductRecord, *, photo_is_stored: bool, photo_is_readable: bool
) -> Outcome:
    if not scene.get("photo_key"):
        return Outcome("integrity", CANNOT, None, "The ad has no product photo to check.")
    cutout, changed = scene.get("cutout_key"), None
    if scene["photo_key"] != product.image_path:
        changed = ("The product photo was changed after this ad was made.", "Create the ad again to use the new photo.")
    elif cutout and cutout != cutout_of(product):
        changed = (
            "The photo without its background was changed after this ad was made.",
            "Show the original photo, then remove the background again.",
        )
    if changed:
        return Outcome("integrity", ISSUE, "warning", *changed)
    if not photo_is_stored:
        return Outcome(
            "integrity",
            ISSUE,
            "critical",
            "The original photo is missing from storage.",
            "Upload the product photo again.",
        )
    if not photo_is_readable:
        return Outcome(
            "integrity",
            ISSUE,
            "critical",
            "The product photo could not be read.",
            "Upload the product photo again, then create the ad again.",
        )
    message = "The ad uses your original photo, unchanged."
    if cutout:
        message = "The ad shows your original photo without its background; the product itself is unchanged."
    return Outcome("integrity", VERIFIED, None, message)


def verify_ad(
    scene: dict[str, Any],
    product: ProductRecord,
    brand: BrandRecord,
    *,
    photo_is_stored: bool,
    photo_is_readable: bool = True,
) -> list[Outcome]:
    """Run every built check on an ad's scene against the product and brand facts.

    Args:
        scene: The saved ad, with the "offer" of its brief when it was made for one: its words may repeat that.
        product: The product's details now.
        brand: The brand's details now.
        photo_is_stored: Whether the scene's photo is still in storage.
        photo_is_readable: Whether the renderer can draw that photo; only looked at when it is stored.
    """
    return [
        _price(scene, product),
        *_claims(scene, product, brand),
        _brand(scene, brand),
        _integrity(scene, product, photo_is_stored=photo_is_stored, photo_is_readable=photo_is_readable),
    ]


def overall(outcomes: list[Outcome]) -> str:
    """Return the overall result: any issue wins, then any cannot-verify (or no checks), else verified."""
    results = {o.result for o in outcomes}
    if ISSUE in results:
        return ISSUE
    if not results or CANNOT in results:
        return CANNOT
    return VERIFIED
