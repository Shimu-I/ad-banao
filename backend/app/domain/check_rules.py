"""The rules an ad is checked against. A finding of a check run names one of them (P3-08, ADR 0031)."""

from dataclasses import dataclass

RULESET_VERSION = 9
"""Raise it whenever a rule is added, removed or decides differently (test_version_numbers.py sees most such changes).
0 marks runs from before it was recorded."""


@dataclass(frozen=True)
class RuleDefinition:
    """One rule.

    Attributes:
        code: Its name in the database; never reused for another rule.
        module: The part of the ad it looks at.
        tier: 1 for rules on the scene, 2 for reading the picture back, 3 for an AI's opinion.
        severity: How serious a problem is unless the finding says otherwise.
        blocking: Whether a problem stops the approval.
        description: What it checks.
    """

    code: str
    module: str
    tier: int
    severity: str
    blocking: bool
    description: str


RULES = (
    RuleDefinition(
        "price_matches", "price", 1, "critical", True, "The price and unit on the ad are the product's price and unit."
    ),
    RuleDefinition(
        "claims_supported",
        "claims",
        1,
        "warning",
        True,
        "The words add no number, claim or contact detail that the product details do not support.",
    ),
    RuleDefinition("brand_name_matches", "brand", 1, "warning", True, "The brand name on the ad is the brand's name."),
    RuleDefinition(
        "photo_unchanged", "integrity", 1, "critical", True, "The ad shows the product's own photo, stored unchanged."
    ),
    RuleDefinition(
        "text_contrast", "quality", 1, "critical", True, "The words stand out from what is behind them (WCAG 2.2)."
    ),
    RuleDefinition("text_size", "quality", 1, "suggestion", False, "The letters are big enough for the format."),
    RuleDefinition("calm_background", "quality", 1, "suggestion", False, "The background behind the words is calm."),
    RuleDefinition("text_off_product", "quality", 1, "warning", False, "No words cover the product."),
    RuleDefinition(
        "safe_zone", "quality", 1, "warning", False, "No words where the platform covers or cuts the picture."
    ),
    RuleDefinition("text_share", "quality", 1, "suggestion", False, "Words fill at most a fifth of the picture."),
    RuleDefinition(
        "offer_maths", "price", 1, "critical", True, "A discount in the words is the one between the two prices."
    ),
    RuleDefinition("offer_running", "price", 1, "critical", True, "The offer the ad was made for is not over."),
    RuleDefinition(
        "logo_matches", "brand", 1, "warning", False, "The logo on the ad is the brand's logo, stored unchanged."
    ),
    RuleDefinition(
        "words_read_back", "ocr", 2, "suggestion", False, "A reader finds the ad's words in the finished picture."
    ),
    RuleDefinition(
        "product_pixels",
        "integrity",
        1,
        "critical",
        True,
        "The product in the finished picture looks like the product's photo.",
    ),
    RuleDefinition(
        "ai_opinion", "opinion", 3, "suggestion", False, "An AI that looked at the finished ad finds that it works."
    ),
)
"""Every rule that is built. A new one also needs its code in app/verification/rules, and a migration that adds
its row to check_rules."""
