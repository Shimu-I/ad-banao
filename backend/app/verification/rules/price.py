"""The price and the unit on the ad are the product's."""

from typing import Any

from app.domain.catalog import Language
from app.domain.money import format_price
from app.domain.records import ProductRecord
from app.verification.rules.base import CANNOT, ISSUE, VERIFIED, Finding, RuleContext, SceneRule


def _facts_on_ad(product: ProductRecord, language: str) -> dict[str, str]:
    """The prices and the unit as an ad in this language shows them; empty where the product has none."""
    amounts = {"price": product.price, "original_price": product.original_price}
    prices = {
        key: format_price(amount, product.currency, language) if amount else "" for key, amount in amounts.items()
    }
    return {**prices, "unit": product.unit or ""}


class PriceMatches(SceneRule):
    """Compares the price, the price before and the unit with the product as it is now."""

    code = "price_matches"

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding about all three."""
        scene, product = ctx.scene, ctx.product
        if product.price is None:
            return [
                Finding(
                    "price",
                    CANNOT,
                    None,
                    "The product has no price to compare with.",
                    "Add the price to the product.",
                    code="price_unknown",
                )
            ]
        now = _facts_on_ad(product, scene.get("language") or Language.EN)
        english = _facts_on_ad(product, Language.EN)  # Bangla ads had English digits before P5-12
        shown = {key: scene.get(key, "") for key in now}
        wrong = {
            key: {"on_ad": shown[key], "product": now[key]} for key in now if shown[key] not in (now[key], english[key])
        }
        if not wrong:
            message = f"Price {now['price']} matches the product."
            return [Finding("price", VERIFIED, None, message, code="price_ok", values={"price": now["price"]})]
        parts = ", ".join(
            f"{key.replace('_', ' ')}: ad shows {one['on_ad'] or 'nothing'}, product has {one['product'] or 'nothing'}"
            for key, one in wrong.items()
        )
        return [
            Finding(
                "price",
                ISSUE,
                "critical",
                f"The ad no longer matches the product ({parts}).",
                "Create the ad again so it uses the current details.",
                wrong,
                code="price_differs",
                values=wrong,
            )
        ]

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """The product's price and unit as they are now."""
        if ctx.product.price is None:
            return None
        return dict(_facts_on_ad(ctx.product, ctx.scene.get("language") or Language.EN))
