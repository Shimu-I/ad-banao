"""What the reply to each AI task must contain. Extra keys (such as a model's reasoning) are ignored."""

from typing import Annotated

from pydantic import BaseModel, StrictBool, StringConstraints

from app.domain.catalog import AdSize, GoalId, Language, OccasionId, SegmentId

Words = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class CopyReply(BaseModel):
    """The four texts of an ad. Lengths and facts are checked by app.domain.generation, which may ask again."""

    description: Words
    headline: Words
    tagline: Words
    cta: Words


class BriefReply(BaseModel):
    """What an ad described in free words asks for; null for what the words do not say.

    `goal` has no default, so that a reply about something else is not taken for an empty brief.
    """

    goal: GoalId | None
    segment: SegmentId | None = None
    occasion: OccasionId | None = None
    language: Language | None = None
    size: AdSize | None = None
    price: str | int | float | None = None
    original_price: str | int | float | None = None
    offer_text: str | None = None


class PhotoVerdict(BaseModel):
    """What the photo check saw. Only true and false are accepted, so a vague answer is never a pass."""

    adult: StrictBool
    violent_or_disturbing: StrictBool
    hateful_symbols: StrictBool = False
