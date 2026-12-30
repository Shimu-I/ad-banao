"""Request and response schemas for audiences, briefs and the draft of a brief."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from app.domain.briefs import MAX_QUESTIONS, OFFER_LENGTH, BriefField
from app.domain.catalog import (
    AdSize,
    GenderFocus,
    GoalId,
    Language,
    LocationType,
    OccasionId,
    ReadingLevel,
    SegmentId,
    SpendingLevel,
)
from app.schemas.pagination import CursorPage, CursorQuery
from app.schemas.profiles import clean_texts
from app.schemas.types import DbId, UtcDateTime

MIN_AGE = 13
MAX_AGE = 100
MAX_INTERESTS = 10
MAX_INTEREST = 40
MAX_FREE_TEXT = 1000
AGES_MIXED_UP = "the youngest age cannot be above the oldest"

Age = Annotated[int, Field(ge=MIN_AGE, le=MAX_AGE)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


def _given(value: object) -> object:
    if value is None:
        raise ValueError("cannot be null")
    return value


class _AudienceFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    age_min: Age | None = None
    age_max: Age | None = None
    gender_focus: GenderFocus | None = None
    location_type: LocationType | None = None
    language: Language | None = None
    reading_level: ReadingLevel | None = None
    spending: SpendingLevel | None = None
    interests: list[str] | None = None

    _needed = field_validator(
        "name", "age_min", "age_max", "gender_focus", "language", "reading_level", "interests", mode="before"
    )(_given)

    @field_validator("interests")
    @classmethod
    def _interests(cls, value: list[str]) -> list[str]:
        return clean_texts(value, max_items=MAX_INTERESTS, max_length=MAX_INTEREST, label="interest")

    @model_validator(mode="after")
    def _ages_in_order(self) -> Self:
        if self.age_min is not None and self.age_max is not None and self.age_min > self.age_max:
            raise ValueError(AGES_MIXED_UP)
        return self


class AudienceCreate(_AudienceFields):
    """The form of a new audience. Only the name is needed; no place or spending means any."""

    name: Name
    age_min: Age = 18
    age_max: Age = 65
    gender_focus: GenderFocus = GenderFocus.ANY
    language: Language = Language.BN
    reading_level: ReadingLevel = ReadingLevel.EVERYDAY
    interests: list[str] = Field(default_factory=list)


class AudienceUpdate(_AudienceFields):
    """Only fields that are sent are changed."""


class AudienceRead(BaseModel):
    """An audience as the API returns it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    age_min: int
    age_max: int
    gender_focus: GenderFocus
    location_type: LocationType | None
    language: Language
    reading_level: ReadingLevel
    spending: SpendingLevel | None
    interests: list[str]
    is_archived: bool
    created_at: UtcDateTime
    updated_at: UtcDateTime


class AudienceListQuery(CursorQuery):
    """Which audiences to list."""

    include_archived: bool = False


class AudiencePage(CursorPage[AudienceRead]):
    """One page of audiences."""


class BriefFields(BaseModel):
    """What a brief says besides its product and its goal. The buyers are a segment or an own audience, never both."""

    model_config = ConfigDict(extra="forbid")

    segment: SegmentId | None = None
    audience_id: DbId | None = None
    occasion: OccasionId | None = None
    offer_text: str | None = Field(default=None, max_length=OFFER_LENGTH)
    offer_ends_on: date | None = None
    language: Language | None = None
    size: AdSize | None = None
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("offer_text", "notes")
    @classmethod
    def _free_text(cls, value: str | None) -> str | None:
        return (value.strip() or None) if value is not None else None

    @field_validator("offer_ends_on")
    @classmethod
    def _not_over(cls, value: date | None) -> date | None:
        # The UTC day begins after the day in Bangladesh, so an offer that ends today is never refused there.
        if value is not None and value < datetime.now(UTC).date():
            raise ValueError("the offer is already over on this day")
        return value

    @model_validator(mode="after")
    def _one_kind_of_buyers(self) -> Self:
        if self.segment is not None and self.audience_id is not None:
            raise ValueError("choose a segment or an audience, not both")
        return self


class BriefCreate(BriefFields):
    """The form of a new brief. What is left out gets a default that fits the buyers."""

    product_id: DbId
    goal: GoalId


class BriefUpdate(BriefFields):
    """Only fields that are sent are changed. The product stays the same."""

    goal: GoalId | None = None

    _needed = field_validator("goal", "language", "size", mode="before")(_given)


class BriefRead(BaseModel):
    """A brief as the API returns it. The price is not in it: it belongs to the product."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str
    goal: GoalId
    segment: SegmentId | None
    audience_id: int | None
    occasion: OccasionId | None
    offer_text: str | None
    offer_ends_on: date | None
    language: Language
    size: AdSize
    notes: str | None
    is_archived: bool
    created_at: UtcDateTime
    updated_at: UtcDateTime


class BriefListQuery(CursorQuery):
    """Which briefs to list."""

    product_id: DbId | None = None
    include_archived: bool = False


class BriefPage(CursorPage[BriefRead]):
    """One page of briefs."""


class BriefDraftRequest(BaseModel):
    """An ad described in the seller's own words, and the product when it is already chosen."""

    model_config = ConfigDict(extra="forbid")

    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_FREE_TEXT)]
    product_id: DbId | None = None


class BriefDraftRead(BaseModel):
    """The form filled in from free words; nothing is stored.

    Attributes:
        inferred_fields: Every field that was filled in from the words, for the person to look at.
        questions: The fields that are still needed, at most two.
        source: Who read the words: an AI provider, or "basic" for plain rules.
    """

    product_id: int | None
    goal: GoalId | None
    price: Decimal | None
    original_price: Decimal | None
    offer_text: str | None
    segment: SegmentId | None
    audience_id: int | None
    occasion: OccasionId | None
    language: Language | None
    size: AdSize | None
    inferred_fields: list[BriefField]
    questions: Annotated[list[BriefField], Field(max_length=MAX_QUESTIONS)]
    source: str
