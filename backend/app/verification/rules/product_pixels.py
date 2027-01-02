"""The product in the finished picture looks like the seller's photo (P6-08, ADR 0062)."""

from typing import Any

from app.domain.product_look import ProductLook
from app.verification.rules.base import CANNOT, ISSUE, VERIFIED, Finding, RuleContext, SceneRule

_ENOUGH = 0.1  # of the product's squares: fewer say too little about the whole
_MESSAGES = {
    "product_ok": ("The product in the finished picture looks like your photo.", None),
    "product_changed": (
        "The product in the finished picture does not look like your photo.",
        "Open the ad and save it again, so that it is drawn from your photo.",
    ),
    "picture_missing": (
        "The finished picture is missing or cannot be read.",
        "Open the ad and save it again.",
    ),
    "picture_old": (
        "This picture was made by an older version, so the product could not be compared with your photo.",
        "Open the ad and save it again.",
    ),
    "product_hidden": (
        "Too little of the product is free to compare it with your photo.",
        "Move the words off the product, or make the product bigger.",
    ),
}
_RESULTS = {"product_ok": VERIFIED, "picture_old": CANNOT, "product_hidden": CANNOT}


class ProductPixels(SceneRule):
    """It blocks: an ad must never show a product that the seller does not have (invariant 1)."""

    code = "product_pixels"

    def applies(self, ctx: RuleContext) -> bool:
        """When the ad was looked at and shows the product's photo."""
        return ctx.picture is not None and ctx.picture.look is not None

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding, with the numbers it rests on."""
        look = (ctx.picture.look if ctx.picture else None) or ProductLook()
        code = _verdict(look)
        message, suggestion = _MESSAGES[code]
        evidence = {name: getattr(look, name) for name in ("squares", "compared", "different", "largest")}
        return [Finding("integrity", _RESULTS.get(code, ISSUE), None, message, suggestion, evidence, code=code)]

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """Nothing in the scene is wrong, only its picture: see wants_redraw()."""
        return None

    def wants_redraw(self, ctx: RuleContext) -> bool:
        """When the picture is gone or shows another product; the new one is drawn from the seller's photo."""
        return any(one.result == ISSUE for one in self.check(ctx))


def _verdict(look: ProductLook) -> str:
    if not look.has_picture:
        return "picture_missing"
    if look.different:
        return "picture_old" if look.is_outdated else "product_changed"
    return "product_ok" if look.compared > _ENOUGH * look.squares else "product_hidden"
