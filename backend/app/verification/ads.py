"""Checks on a saved ad, using only what we can really test today.

Each check says one of three things: verified, issue found, or cannot verify. Nothing here is a guess:
- price: the price on the ad is the product's price now (and the unit matches).
- claims: the words add no number, price, currency, contact or risky claim that the product details do not support.
- brand: the brand name on the ad is the brand's name now.
- integrity: the ad is drawn from the product's own photo, and that photo is still stored unchanged.
Reading the words back out of the finished picture (OCR) is not built yet, so it is not listed and not claimed.
Pure logic: no database or web imports.
"""

from dataclasses import dataclass, field

from app.domain.generation import money
from app.domain.grounding import check_generated_text, facts_from_product

VERIFIED, ISSUE, CANNOT = "verified", "issue_found", "cannot_verify"


@dataclass(frozen=True)
class Outcome:
    module: str  # price, claims, brand, integrity
    result: str  # verified, issue_found, cannot_verify
    severity: str | None  # critical, warning, or None when verified
    message: str
    suggestion: str | None = None
    evidence: dict = field(default_factory=dict)


def _price(scene, product) -> Outcome:
    if product.price is None:
        return Outcome("price", CANNOT, None, "The product has no price to compare with.", "Add the price to the product.")
    now = {"price": money(product.price, product.currency), "unit": product.unit or ""}
    if product.original_price:
        now["original_price"] = money(product.original_price, product.currency)
    else:
        now["original_price"] = ""
    shown = {key: scene.get(key, "") for key in now}
    wrong = {key: {"on_ad": shown[key], "product": now[key]} for key in now if shown[key] != now[key]}
    if wrong:
        parts = ", ".join(f"{k.replace('_', ' ')}: ad shows {v['on_ad'] or 'nothing'}, product has {v['product'] or 'nothing'}" for k, v in wrong.items())
        return Outcome("price", ISSUE, "critical", f"The ad no longer matches the product ({parts}).", "Create the ad again so it uses the current details.", wrong)
    return Outcome("price", VERIFIED, None, f"Price {now['price']} matches the product.")


def _claims(scene, product, brand) -> list[Outcome]:
    texts = {name: scene.get(name, "") for name in ("headline", "tagline", "cta", "description")}
    issues = check_generated_text(texts, facts_from_product(product, brand))
    if not issues:
        return [Outcome("claims", VERIFIED, None, "The words add no numbers, claims or contact details beyond the product details.")]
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


def _brand(scene, brand) -> Outcome:
    if scene.get("brand_name") != brand.name:
        return Outcome("brand", ISSUE, "warning", f"The ad says {scene.get('brand_name')!r} but the brand is now {brand.name!r}.", "Create the ad again.")
    return Outcome("brand", VERIFIED, None, f"Brand name {brand.name!r} matches.")


def _integrity(scene, product, photo_is_stored: bool) -> Outcome:
    if not scene.get("photo_key"):
        return Outcome("integrity", CANNOT, None, "The ad has no product photo to check.")
    if scene["photo_key"] != product.image_path:
        return Outcome("integrity", ISSUE, "warning", "The product photo was changed after this ad was made.", "Create the ad again to use the new photo.")
    if not photo_is_stored:
        return Outcome("integrity", ISSUE, "critical", "The original photo is missing from storage.", "Upload the product photo again.")
    return Outcome("integrity", VERIFIED, None, "The ad uses your original photo, unchanged.")


def verify_ad(scene: dict, product, brand, *, photo_is_stored: bool) -> list[Outcome]:
    return [_price(scene, product), *_claims(scene, product, brand), _brand(scene, brand), _integrity(scene, product, photo_is_stored)]


def overall(outcomes: list[Outcome]) -> str:
    results = {o.result for o in outcomes}
    if ISSUE in results:
        return ISSUE
    if not results or CANNOT in results:
        return CANNOT
    return VERIFIED
