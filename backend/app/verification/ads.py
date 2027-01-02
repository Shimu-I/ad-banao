"""Checks on a saved ad, using only what we can really test today.

Each check says one of three things: verified, issue found, or cannot verify. Nothing here is a guess. The checks are
the rules in app/verification/rules. Reading the words back out of the finished picture (OCR) happens in the browser,
when the seller asks for it; until then it is named as not checked. Pure logic: no database or web imports.
"""

from typing import Any

from app.domain.check_rules import RULES
from app.domain.records import BrandRecord, ProductRecord
from app.verification.rules import CANNOT, ISSUE, VERIFIED, Finding, RuleContext, run_rules

__all__ = ["CANNOT", "ISSUE", "VERIFIED", "Outcome", "overall", "verify_ad"]

Outcome = Finding


def verify_ad(
    scene: dict[str, Any],
    product: ProductRecord,
    brand: BrandRecord,
    *,
    photo_is_stored: bool,
    photo_is_readable: bool = True,
) -> list[Outcome]:
    """Run every built rule with the catalogue as the code has it; the app itself reads check_rules.

    Args:
        scene: The saved ad, with the "offer" of its brief when it was made for one: its words may repeat that.
        product: The product's details now.
        brand: The brand's details now.
        photo_is_stored: Whether the scene's photo is still in storage.
        photo_is_readable: Whether the renderer can draw that photo; only looked at when it is stored.
    """
    return run_rules(RuleContext(scene, product, brand, photo_is_stored, photo_is_readable), RULES)


def overall(outcomes: list[Outcome]) -> str:
    """Return the overall result of the rules that block: any issue wins, then any cannot-verify, else verified.

    Without a finding of a blocking rule the result is cannot-verify: advice alone proves nothing.
    """
    results = {one.result for one in outcomes if one.blocking}
    if ISSUE in results:
        return ISSUE
    if not results or CANNOT in results:
        return CANNOT
    return VERIFIED
