"""What the reply to each AI task must contain. Extra keys (such as a model's reasoning) are ignored."""

from typing import Annotated

from pydantic import BaseModel, Field, StrictBool, StringConstraints

from app.domain.catalog import VARIANTS, AdSize, BackgroundSource, GoalId, Language, OccasionId, SegmentId
from app.domain.opinion import BEST, WORST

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


class TextVerdict(BaseModel):
    """What a painted background shows that it must not. All four have to be answered, or it is no answer."""

    text: StrictBool
    objects: StrictBool
    people: StrictBool
    flags: StrictBool


class PlanCopyReply(BaseModel):
    """The words of a planned variant in one language."""

    headline: Words
    tagline: str = ""
    description: Words


class BackgroundReply(BaseModel):
    """The background of a planned variant. Tags and prompt only help to find or paint a picture."""

    source: BackgroundSource
    tags: list[str] = Field(default_factory=list)
    prompt: str = ""


class WhyReply(BaseModel):
    """Reasons for the seller; one that is missing gets the app's own."""

    layout: str = ""
    palette: str = ""
    fonts: str = ""
    background: str = ""


class StrategyReply(BaseModel):
    """The idea behind a plan, for the seller."""

    angle: str = ""
    message: str = ""


class VariantReply(BaseModel):
    """One planned ad. app.ai.planner.plan checks that each id was among the choices."""

    archetype_id: str
    palette: str
    type_pair: str
    cta: str
    copy_en: PlanCopyReply
    copy_bn: PlanCopyReply
    background: BackgroundReply
    why: WhyReply = Field(default_factory=WhyReply)


class PlanReply(BaseModel):
    """The plan for a brief."""

    strategy: StrategyReply = Field(default_factory=StrategyReply)
    variants: Annotated[list[VariantReply], Field(min_length=VARIANTS, max_length=VARIANTS)]


class JudgementReply(BaseModel):
    """One score of a critic and why, in both languages."""

    score: int = Field(ge=WORST, le=BEST)
    note_en: str | None = None
    note_bn: str | None = None


class CriticReply(BaseModel):
    """What a critic thinks of an ad. app.ai.critic checks that everything that was asked is there."""

    tone_fit: JudgementReply | None = None
    focal_point: JudgementReply | None = None
    clutter: JudgementReply | None = None
    audience_fit: JudgementReply | None = None
