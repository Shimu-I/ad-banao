"""The design of an ad for a brief: three variants, each with its words and every choice (table design_specs).

The price block of an ad is not in it: that is drawn from the product. Colours are, worked out from the brand of today.
"""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.domain.catalog import AdSize, GoalId, Language, OccasionId, SegmentId

VARIANTS = 3
BRAND_COLOURS = "brand"
"""The palette of a brand that has its own colours; every other palette is a look of the playbook."""
MAX_TAGS = 5
MAX_TAG = 30  # characters
MAX_REASON = 200
MAX_BACKGROUND_PROMPT = 300

Id = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)]
Colour = Annotated[str, StringConstraints(pattern=r"^#[0-9a-f]{6}$")]
Reason = Annotated[str, Field(min_length=1, max_length=MAX_REASON)]
Tag = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9 -]*$", max_length=MAX_TAG)]


class BackgroundSource(StrEnum):
    """Where the background should come from. app.services.backgrounds takes the next one when there is none."""

    LIBRARY = "library"
    GENERATED = "generated"
    PROCEDURAL = "procedural"


class _Part(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Strategy(_Part):
    """The idea behind all variants, for the seller to read."""

    angle: Reason
    message: Reason


class AdCopy(_Part):
    """The words of a variant in one language.

    Attributes:
        headline: The main line.
        tagline: The second line; may be empty.
        description: The text to post with the ad.
        cta: The button, from the playbook.
        badge: The corner mark, made by code from the facts; None for no badge.
    """

    headline: Annotated[str, Field(min_length=1, max_length=60)]
    tagline: Annotated[str, Field(max_length=90)]
    description: Annotated[str, Field(min_length=1, max_length=600)]
    cta: Annotated[str, Field(min_length=1, max_length=25)]
    badge: Annotated[str, Field(min_length=1, max_length=20)] | None = None


class PaletteRoles(_Part):
    """The colours by what they are for (app.domain.palette.Palette)."""

    background: Colour
    surface: Colour
    text: Colour
    accent: Colour
    on_accent: Colour


class Background(_Part):
    """The picture behind the ad: where to look first, words to find one in the library, and what to paint."""

    source: BackgroundSource
    tags: Annotated[tuple[Tag, ...], Field(min_length=1, max_length=MAX_TAGS)]
    prompt: Annotated[str, Field(min_length=1, max_length=MAX_BACKGROUND_PROMPT)]


class Rationale(_Part):
    """Why each choice fits, in the seller's language."""

    layout: Reason
    palette: Reason
    fonts: Reason
    background: Reason


class Variant(_Part):
    """One ad the seller can pick."""

    archetype_id: Id
    palette: Id
    palette_roles: PaletteRoles
    type_pair: Id
    copy_en: AdCopy
    copy_bn: AdCopy
    background: Background
    rationale: Rationale


class DesignSpec(_Part):
    """What was planned for a brief, and with which version of the playbook."""

    playbook_version: Annotated[int, Field(ge=1)]
    goal: GoalId
    segment: SegmentId
    occasion: OccasionId | None
    language: Language
    size: AdSize
    strategy: Strategy
    variants: Annotated[tuple[Variant, ...], Field(min_length=VARIANTS, max_length=VARIANTS)]
