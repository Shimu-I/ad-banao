"""Runs the built rules that the catalogue (check_rules) lists, and puts what it says about them on their findings."""

import logging
from collections.abc import Iterable, Sequence
from dataclasses import replace

from app.domain.check_rules import RuleDefinition
from app.verification.rules.base import ISSUE, Finding, Rule, RuleContext
from app.verification.rules.brand import BrandNameMatches
from app.verification.rules.claims import ClaimsSupported
from app.verification.rules.integrity import PhotoUnchanged
from app.verification.rules.logo import LogoMatches
from app.verification.rules.offer import OfferMaths, OfferRunning
from app.verification.rules.opinion import AiOpinion
from app.verification.rules.price import PriceMatches
from app.verification.rules.product_pixels import ProductPixels
from app.verification.rules.read_back import WordsReadBack
from app.verification.rules.readability import READABILITY

logger = logging.getLogger(__name__)

SERVER_TIER = 1
REGISTRY: tuple[Rule, ...] = (
    PriceMatches(),
    ClaimsSupported(),
    BrandNameMatches(),
    PhotoUnchanged(),
    *READABILITY,
    OfferMaths(),
    OfferRunning(),
    LogoMatches(),
    WordsReadBack(),
    ProductPixels(),
    AiOpinion(),
)
"""Every built rule, in the order of their findings. A new one also needs its row in app/domain/check_rules.py."""


class RuleMissingError(Exception):
    """A built rule has no row in the catalogue. Going on would call an ad verified that was not fully checked."""


def run_rules(
    ctx: RuleContext, definitions: Iterable[RuleDefinition], rules: Sequence[Rule] = REGISTRY
) -> list[Finding]:
    """What the rules find on an ad, in the order of the rules.

    Args:
        ctx: The ad and the facts.
        definitions: The rows of check_rules. They decide the module, the usual severity and what blocks.
        rules: The built rules.

    Raises:
        RuleMissingError: A built rule is not in `definitions`.
    """
    catalogue = {one.code: one for one in definitions}
    built = {rule.code for rule in rules}
    if missing := built - catalogue.keys():
        raise RuleMissingError(f"no row in check_rules for: {', '.join(sorted(missing))}")
    unknown = sorted(one.code for one in catalogue.values() if one.tier == SERVER_TIER and one.code not in built)
    if unknown:  # a deploy adds the rows of the next version while this one still runs
        logger.warning("rules this version does not know: %s", ", ".join(unknown))
    return [
        _described(finding, catalogue[rule.code]) for rule in rules if rule.applies(ctx) for finding in rule.check(ctx)
    ]


def _described(finding: Finding, definition: RuleDefinition) -> Finding:
    severity = finding.severity
    if severity is None and finding.result == ISSUE:
        severity = definition.severity
    return replace(
        finding, rule=definition.code, module=definition.module, severity=severity, blocking=definition.blocking
    )
