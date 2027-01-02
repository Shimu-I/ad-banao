"""What a rule is, what it is given and what it finds (P6-01, ADR 0056)."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Protocol, runtime_checkable

from app.domain.opinion import Opinion
from app.domain.readability import MeasuredAd
from app.domain.records import BrandRecord, ProductRecord

VERIFIED, ISSUE, CANNOT = "verified", "issue_found", "cannot_verify"


@dataclass(frozen=True)
class Finding:
    """One result of a rule. The rule fills in what it found; the engine adds what the catalogue says about the rule.

    Attributes:
        module: The part of the ad: price, claims, brand, integrity, ...
        result: verified, issue_found or cannot_verify.
        severity: critical, warning or suggestion; None when verified, or to take the catalogue's.
        message: The result in English.
        suggestion: What the seller can do, in English.
        evidence: What was compared. It is part of the recorded decisions of a ruleset version.
        rule: The code of the rule.
        code: Names the message, so that a page can say it in another language.
        values: What to put into that message.
        blocking: Whether a problem stops the approval.
        fixed_by: Who repaired it: "rules", or the AI that wrote the new words. Empty when nobody did.
    """

    module: str
    result: str
    severity: str | None
    message: str
    suggestion: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)
    rule: str = ""
    code: str = ""
    values: dict[str, Any] = field(default_factory=dict)
    blocking: bool = True
    fixed_by: str = ""


@dataclass(frozen=True)
class NewWords:
    """Texts for the ad that passed the fact check, for a fix that needs other words.

    Attributes:
        texts: Headline, tagline, button (cta) and description.
        source: Who wrote them, as in the scene's `copy_source`.
    """

    texts: Mapping[str, str]
    source: str


@dataclass(frozen=True)
class RuleContext:
    """What the rules may look at.

    Attributes:
        scene: The saved ad, with the "offer" of its brief when it was made for one: its words may repeat that.
        product: The product's details now.
        brand: The brand's details now.
        photo_is_stored: Whether the scene's photo is still in storage.
        photo_is_readable: Whether the renderer can draw that photo; only looked at when it is stored.
        picture: The ad as it was drawn and measured; None when it was not.
        could_draw: False when the ad was to be drawn and could not be.
        offer_ends_on: The last day of the offer in the ad's brief, if it names one.
        today: The day of the check.
        logo_is_stored: Whether the scene's logo is still in storage.
        logo_is_intact: Whether that logo is the uploaded file and can be drawn; only looked at when it is stored.
        words: Other words for a fix; None when there are none.
        read: What the browser read in the finished picture, by piece; None when nobody read it.
        opinion: What an AI thinks of the finished picture; None when none was asked.
    """

    scene: dict[str, Any]
    product: ProductRecord
    brand: BrandRecord
    photo_is_stored: bool
    photo_is_readable: bool = True
    picture: MeasuredAd | None = None
    could_draw: bool = True
    offer_ends_on: date | None = None
    today: date | None = None
    logo_is_stored: bool = True
    logo_is_intact: bool = True
    words: NewWords | None = None
    read: Mapping[str, str] | None = None
    opinion: Opinion | None = None


@runtime_checkable
class Rule(Protocol):
    """One check. It is pure: no database, no network."""

    @property
    def code(self) -> str:
        """Its name in check_rules."""
        ...

    @property
    def tier(self) -> int:
        """1 for rules on the scene, 2 for reading the picture back, 3 for an AI's opinion."""
        ...

    def applies(self, ctx: RuleContext) -> bool:
        """Whether there is anything to check on this ad."""
        ...

    def check(self, ctx: RuleContext) -> list[Finding]:
        """What it found; at least one finding, also when all is well."""
        ...


@runtime_checkable
class FixableRule(Rule, Protocol):
    """A rule that can also repair what it finds."""

    def fix(self, ctx: RuleContext) -> dict[str, Any] | None:
        """The fields of the scene to change, or None when it cannot help."""
        ...


@runtime_checkable
class WordsRule(FixableRule, Protocol):
    """A rule whose fix may need new words."""

    def wants_words(self, ctx: RuleContext) -> bool:
        """Whether its fix needs them for this ad."""
        ...


@runtime_checkable
class RedrawRule(FixableRule, Protocol):
    """A rule about the saved picture, whose fix may be to draw the same scene again."""

    def wants_redraw(self, ctx: RuleContext) -> bool:
        """Whether a new drawing could help this ad."""
        ...


class SceneRule:
    """What the rules on the scene share: tier 1, and every ad has something to check."""

    tier = 1

    def applies(self, ctx: RuleContext) -> bool:
        """Always."""
        return True
