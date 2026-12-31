"""The ads suggested for a brief, as the API returns them."""

from pydantic import BaseModel

from app.domain.catalog import BackgroundSource
from app.schemas.types import UtcDateTime


class StrategyRead(BaseModel):
    """The idea behind all three."""

    angle: str
    message: str


class ReasonsRead(BaseModel):
    """Why each choice fits, in the language of the person who asked."""

    layout: str
    palette: str
    fonts: str
    background: str | None  # none when the background came from elsewhere than planned; see background_source


class VariantRead(BaseModel):
    """One suggested ad."""

    number: int  # from 1
    headline: str
    tagline: str
    cta: str
    badge: str | None
    description: str
    reasons: ReasonsRead
    background_source: BackgroundSource  # where the background really came from
    image_url: str
    ad_id: int | None  # the ad that was made from it, once it was picked


class DesignRead(BaseModel):
    """Three suggested ads for a brief. They can be picked until they expire."""

    id: int
    brief_id: int
    source: str  # the AI provider that planned them, or "basic" for the rules
    strategy: StrategyRead
    variants: list[VariantRead]
    created_at: UtcDateTime
    expires_at: UtcDateTime
