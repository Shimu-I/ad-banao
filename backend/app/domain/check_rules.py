"""The rules an ad is checked against. A finding of a check run names one of them (P3-08, ADR 0031)."""

from dataclasses import dataclass

RULESET_VERSION = 1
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
)
"""Every rule that is built. A new one also needs a migration that adds its row to check_rules."""

_BY_MODULE = {rule.module: rule for rule in RULES}


def rule_for(module: str) -> RuleDefinition:
    """The rule of a module; each module has one until the rule engine (P6-01)."""
    return _BY_MODULE[module]
