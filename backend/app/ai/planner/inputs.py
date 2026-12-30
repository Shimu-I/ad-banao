"""What the planner has to know. Plain values, so that no database is open while an AI is asked."""

from dataclasses import dataclass, field, replace
from datetime import date

from app.domain.catalog import AdSize, GenderFocus, Language, ReadingLevel
from app.domain.grounding import Facts


@dataclass(frozen=True)
class Buyers:
    """Who should buy: a group of the playbook, or the values of the seller's own audience.

    Attributes:
        segment: The group; None for an own audience.
        age_min: The youngest.
        age_max: The oldest.
        gender_focus: Whom the ad speaks to.
        location: Where they live; None for anywhere.
        spending: What they usually spend; None for any.
        interests: What they like, in the seller's words.
        reading_level: How much text they read with ease; None for that of the group.
    """

    segment: str | None = None
    age_min: int = 18
    age_max: int = 65
    gender_focus: str = GenderFocus.ANY
    location: str | None = None
    spending: str | None = None
    interests: tuple[str, ...] = ()
    reading_level: str | None = None


@dataclass(frozen=True)
class BrandVoice:
    """How the brand looks and speaks; its tone is in the facts. An empty value leaves the choice to the planner.

    Attributes:
        swatches: Its colours as #rrggbb, the main one first.
        type_pair: Its fonts, an id of the playbook.
        traits: Words for its character.
        vision: What it stands for.
        style: How its ads should look.
        words_always: Phrases that belong in its ads.
        words_never: Phrases that must stay out of them.
    """

    swatches: tuple[str, ...] = ()
    type_pair: str | None = None
    traits: tuple[str, ...] = ()
    vision: str = ""
    style: str = ""
    words_always: tuple[str, ...] = ()
    words_never: tuple[str, ...] = ()


@dataclass(frozen=True)
class PlanInput:
    """A brief with its product, brand and buyers.

    Attributes:
        facts: What the ad may say about the product.
        goal: What the ad has to achieve, an id of the playbook.
        buyers: Whom it is for.
        occasion: The festival or season, an id of the playbook.
        offer_text: The offer in the seller's words.
        offer_ends_on: Its last day.
        notes: The seller's wishes. They are no facts.
        language: The language of the ad.
        size: Its format.
        brand: The brand's look and voice.
        reader_language: The language of the person who reads the reasons.
    """

    facts: Facts
    goal: str
    buyers: Buyers = field(default_factory=Buyers)
    occasion: str | None = None
    offer_text: str = ""
    offer_ends_on: date | None = None
    notes: str = ""
    language: str = Language.EN
    size: str = AdSize.FB
    brand: BrandVoice = field(default_factory=BrandVoice)
    reader_language: str = Language.EN

    def all_facts(self) -> Facts:
        """The product's facts together with the offer, whose words and last day the seller wrote too."""
        ends = f" until {self.offer_ends_on.isoformat()}" if self.offer_ends_on else ""
        return replace(self.facts, offer=f"{self.offer_text}{ends}".strip())


def reading_level(buyers: Buyers, usual: ReadingLevel) -> ReadingLevel:
    """The audience's own reading level, or the usual one of its group."""
    return ReadingLevel(buyers.reading_level) if buyers.reading_level else usual
