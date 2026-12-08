"""Request and response shapes for ads. Only pydantic is needed, so this can be tested without a database."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean(value: str | None) -> str | None:
    """Trim; a blank text means "not given"."""
    if value is None:
        return None
    return value.strip() or None


class _AdText(BaseModel):
    model_config = ConfigDict(extra="forbid")

    headline: str | None = Field(default=None, max_length=300)
    tagline: str | None = Field(default=None, max_length=300)
    cta: str | None = Field(default=None, max_length=60)
    description: str | None = Field(default=None, max_length=5000)

    @field_validator("headline", "tagline", "cta", "description")
    @classmethod
    def _trim(cls, value: str | None) -> str | None:
        return _clean(value)


class AdCreate(_AdText):
    """Anything left out is chosen by us: the text is written from the product's facts, the rest use the defaults."""

    size: str = "fb"
    template: str = "forest"
    background: str | None = None  # a key from app.rendering.backgrounds, or none for the plain colour
    language: Literal["en", "bn"] = "en"


class AdUpdate(_AdText):
    """Only what is sent is changed. Send "background": null to go back to the plain colour."""

    size: str | None = None
    template: str | None = None
    background: str | None = None
    language: Literal["en", "bn"] | None = None


class AdRewrite(BaseModel):
    """Ask the AI for a fresh version of one piece of text."""

    model_config = ConfigDict(extra="forbid")

    field: Literal["headline", "tagline", "cta", "description"]


class AdRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str
    status: str
    headline: str | None
    tagline: str | None
    cta: str | None
    description: str | None
    language: str
    size: str
    template: str
    background: str | None
    copy_source: str  # "you", "basic", or the name of the AI provider that wrote the text
    image_url: str
    approved: bool  # True only while the approval still matches the ad as it is now
    created_at: datetime
    updated_at: datetime


class CheckRead(BaseModel):
    module: str  # price, claims, brand, integrity
    result: str  # verified, issue_found, cannot_verify
    severity: str | None
    message: str
    suggestion: str | None
    evidence: dict | None


class VerificationRead(BaseModel):
    ad_id: int
    result: str  # worst result of the checks
    current: bool  # False if the ad was edited after this check, so it must be run again
    checked_at: datetime
    checks: list[CheckRead]
    not_checked: list[str]  # what we do not check yet, said plainly
