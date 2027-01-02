"""The offer on the ad is true: its discount fits the prices, and it is not over (P6-03)."""

import re
import unicodedata
from decimal import Decimal
from typing import Any

from app.domain.grounding import facts_from_product, numbers_in
from app.domain.normalize import check_discount, price_pair_problem
from app.verification.rules.base import ISSUE, VERIFIED, Finding, RuleContext, SceneRule
from app.verification.rules.claims import TEXTS, texts_on_ad
from app.verification.rules.places import layout_of

_TO_BANGLA = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_LESS = r"(?:off\b|discount\b|less\b|ছাড়|ডিসকাউন্ট|কম)"
_PERCENT = r"(\d+(?:\.\d+)?)\s*(?:%|percent\b|শতাংশ|পার্সেন্ট)"
_DISCOUNT = re.compile(
    unicodedata.normalize(
        "NFC",
        rf"{_PERCENT}\s*(?:পর্যন্ত\s*)?{_LESS}|(?:\bsave|\bdiscount(?:\s+of)?|ছাড়|ডিসকাউন্ট)\s*:?\s*(?:up\s+to\s+)?{_PERCENT}",
    ),
    re.I,
)


def _discounts(text: str) -> set[Decimal]:
    """The percentages that the text calls a discount, in either kind of digits."""
    found = _DISCOUNT.findall(unicodedata.normalize("NFC", text))
    return {number for pair in found for one in pair for number in numbers_in(one)}


class OfferMaths(SceneRule):
    """A discount in the words is the one between the two prices, give or take one point."""

    code = "offer_maths"

    def applies(self, ctx: RuleContext) -> bool:
        """Only when the product has both prices. Without them the claims rule looks at every number."""
        return ctx.product.price is not None and ctx.product.original_price is not None

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding: the first thing that is wrong, or that all is well."""
        price, before = ctx.product.price, ctx.product.original_price
        if price is None or before is None:  # applies() said no; asking anyway is a mistake of the caller
            raise ValueError("this rule needs both prices")
        if price_pair_problem(price, before):
            message = "The price before is not higher than the price now, so there is no saving to show."
            advice = "Correct the two prices of the product, or take the price before away."
            return [Finding("price", ISSUE, None, message, advice, code="no_saving")]
        own = _discounts(ctx.scene.get("offer", ""))  # the seller's offer may be about something else, "the second one"
        for field, text in texts_on_ad(ctx.scene).items():
            for said in sorted(_discounts(text) - own):
                result = check_discount(before, price, said)
                if result.consistent:
                    continue
                values = {"field": field, "said": f"{said:f}", "real": f"{result.actual_percent:f}"}
                message = f"The {field} says {said:f}% off, but the prices make it {result.actual_percent:f}%."
                advice = "Correct the discount, or the prices of the product."
                return [Finding("price", ISSUE, None, message, advice, values, code="discount_wrong", values=values)]
        return [Finding("price", VERIFIED, None, "The discount fits the two prices.", code="discount_ok")]

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """The same words with the real discount in whole percent."""
        price, before = ctx.product.price, ctx.product.original_price
        if price is None or before is None or price_pair_problem(price, before):
            return None
        real = facts_from_product(ctx.product).discount_percent
        own = _discounts(ctx.scene.get("offer", ""))

        def corrected(found: re.Match[str]) -> str:
            part = 1 if found.group(1) else 2
            [said] = numbers_in(found.group(part))
            if said in own or check_discount(before, price, said).consistent:
                return found.group(0)
            number = f"{real:f}"
            if not found.group(part).isascii():
                number = number.translate(_TO_BANGLA)
            start = found.start()
            return found.group(0)[: found.start(part) - start] + number + found.group(0)[found.end(part) - start :]

        def right(text: str) -> str:
            plain = unicodedata.normalize("NFC", text)
            fixed = _DISCOUNT.sub(corrected, plain)
            return text if fixed == plain else fixed

        changes: dict[str, Any] = {name: right(ctx.scene[name]) for name in TEXTS if ctx.scene.get(name)}
        layout = layout_of(ctx.scene)
        for extra in layout.get("extras") or []:
            if isinstance(extra, dict) and isinstance(extra.get("text"), str):
                extra["text"] = right(extra["text"])
        return {**changes, "layout": layout} if layout else changes


class OfferRunning(SceneRule):
    """The offer of the brief is not over."""

    code = "offer_running"

    def applies(self, ctx: RuleContext) -> bool:
        """Only for an ad made for a brief that names a last day."""
        return ctx.offer_ends_on is not None and ctx.today is not None

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding about the last day; the offer still runs on that day."""
        last, today = ctx.offer_ends_on, ctx.today
        if last is None or today is None:  # applies() said no; asking anyway is a mistake of the caller
            raise ValueError("this rule needs the last day of the offer and today")
        values = {"last_day": last.isoformat()}
        if last >= today:
            return [Finding("price", VERIFIED, None, f"The offer runs until {last}.", code="offer_ok", values=values)]
        message, advice = (
            f"The offer ended on {last}.",
            "Set a later last day in the brief, or leave the offer out.",
        )
        return [Finding("price", ISSUE, None, message, advice, values, code="offer_over", values=values)]
