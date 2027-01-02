"""Request and response shapes for ads. Only pydantic is needed, so this can be tested without a database."""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.domain.catalog import Language
from app.domain.check_rules import RULES
from app.domain.sentences import say
from app.schemas.pagination import CursorPage, CursorQuery
from app.schemas.types import DbId, UtcDateTime
from app.schemas.words import MessageWords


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
    language: Language = Language.EN
    cutout: bool = False  # show the product without its background; it needs a cutout


AdState = Literal["draft", "needs_fix", "verified", "approved"]
"""Where an ad is in its life, as the view v_ad_state works it out."""

Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


class PieceLayout(BaseModel):
    """Where one piece of the ad sits.

    All numbers are percentages of the picture; anything left out keeps its default.
    """

    model_config = ConfigDict(extra="forbid")

    x: float | None = Field(default=None, ge=0, le=100)
    y: float | None = Field(default=None, ge=0, le=100)
    w: float | None = Field(default=None, ge=5, le=100)
    h: float | None = Field(default=None, ge=5, le=100)
    fs: float | None = Field(default=None, ge=1, le=12)  # text size, percent of the picture width
    color: Color | None = None  # the colour of the words
    fill: Color | None = None  # price, badge and button only: the colour behind the words
    hidden: bool | None = None
    fx: float | None = Field(default=None, ge=0, le=100)  # photo only: which part shows, left to right
    fy: float | None = Field(default=None, ge=0, le=100)  # photo only: top to bottom
    zoom: float | None = Field(default=None, ge=1, le=4)  # photo only


class ExtraText(BaseModel):
    """A text the user added to the ad, with its place and width in percent."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(max_length=20)
    text: str = Field(min_length=1, max_length=200)
    x: float = Field(default=10, ge=0, le=95)
    y: float = Field(default=50, ge=0, le=95)
    w: float = Field(default=40, ge=10, le=100)
    fs: float = Field(default=2.4, ge=1, le=12)
    color: Color | None = None
    hidden: bool | None = None  # kept with the ad but not drawn


class AdLayout(BaseModel):
    """The user's own placement. Sent whole: what is left out goes back to the default."""

    model_config = ConfigDict(extra="forbid")

    photo: PieceLayout | None = None
    logo: PieceLayout | None = None
    headline: PieceLayout | None = None
    tagline: PieceLayout | None = None
    price: PieceLayout | None = None
    button: PieceLayout | None = None
    badge: PieceLayout | None = None  # this one and the contact: only ads made from a suggestion have them
    contact: PieceLayout | None = None
    bg_color: Color | None = None  # the colour of the ad itself (and of the soft panel behind the words)
    panel: bool = True  # the soft panel of the colour behind the words when a picture is the background
    extras: list[ExtraText] = Field(default_factory=list, max_length=6)


class PostInfo(BaseModel):
    """The text to post with the ad, one per platform, and the extra details it is written from."""

    model_config = ConfigDict(extra="forbid")

    texts: dict[
        Annotated[str, StringConstraints(max_length=20)], Annotated[str, StringConstraints(max_length=3000)]
    ] = Field(default_factory=dict, max_length=8)
    info: dict[Annotated[str, StringConstraints(max_length=20)], Annotated[str, StringConstraints(max_length=300)]] = (
        Field(default_factory=dict, max_length=8)
    )


class AdAiBackground(BaseModel):
    """Ask for an AI-painted background in one of the listed moods."""

    model_config = ConfigDict(extra="forbid")

    mood: str


class _AdLook(_AdText):
    """The changes that show in the picture."""

    size: str | None = None
    template: str | None = None
    background: str | None = None
    layout: AdLayout | None = None
    cutout: bool | None = None  # the product without its background, or the photo as it is


class AdUpdate(_AdLook):
    """Only what is sent is changed. Send "background": null to go back to the plain colour."""

    language: Language | None = None
    post: PostInfo | None = None


class AdPreview(_AdLook):
    """Draw a saved ad with changes that are not saved. The photo, logo and price are always the ad's own."""

    ad_id: DbId


class AdRewrite(BaseModel):
    """Ask the AI for a fresh version of one piece of text."""

    model_config = ConfigDict(extra="forbid")

    field: Literal["headline", "tagline", "cta", "description"]


_RULE_CODES = frozenset(rule.code for rule in RULES)


class AdFix(BaseModel):
    """Which problems of an ad to repair."""

    model_config = ConfigDict(extra="forbid")

    rules: list[Annotated[str, StringConstraints(max_length=50)]] | None = Field(
        default=None, min_length=1, max_length=len(RULES)
    )
    """The codes of the rules; left out, every problem is tried."""

    @field_validator("rules")
    @classmethod
    def _known(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and (unknown := set(value) - _RULE_CODES):
            raise ValueError(say("form.unknown_rules", names=", ".join(sorted(unknown))))
        return value


class AdDesign(BaseModel):
    """How a suggested ad was designed: its arrangement, fonts and colours, by their names in the playbook."""

    archetype: str  # see `arrangements` in GET /render/spec
    playbook_version: int
    type_pair: str
    colors: dict[str, str]  # by their role: background, surface, text, accent, on_accent
    slots: list[str]  # the pieces it shows, the most important one first


class AdRead(BaseModel):
    """An ad as the API returns it."""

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
    cutout: bool = False  # True when it shows the product without its background
    layout: dict[str, Any] | None = None  # the user's own placement, as saved
    design: AdDesign | None = None  # none for ads that were not picked from suggestions
    badge: str | None = None  # the offer in a few words; it cannot be edited
    contact: str | None = None  # how to reach the brand, from its profile
    post: dict[str, Any] | None = None  # the social-media post texts and their extra details, as saved
    copy_source: str  # "you", "basic", or the name of the AI provider that wrote the text
    image_url: str
    approved: bool  # True only while the approval still matches the ad as it is now
    created_at: UtcDateTime
    updated_at: UtcDateTime


class AdListQuery(CursorQuery):
    """Which of the user's ads to list."""

    product_id: DbId | None = None
    status: AdState | None = Field(default=None, description="Only the ads in this state.")


class AdPage(CursorPage[AdRead]):
    """One page of the user's ads, newest first."""


class AdVersionRead(BaseModel):
    """One version in the history of an ad."""

    version_no: int  # from 1, in the order the versions were made
    headline: str | None
    size: str
    copy_source: str
    current: bool  # True for the version the ad shows now
    approved: bool  # an approval belongs to this version only
    approved_at: UtcDateTime | None
    created_at: UtcDateTime


class AdVersionPage(CursorPage[AdVersionRead]):
    """One page of an ad's history, newest first."""


class CheckRead(BaseModel):
    """One check result as the API returns it."""

    module: str  # price, claims, brand, integrity
    result: str  # verified, issue_found, cannot_verify
    severity: str | None
    message: str
    suggestion: str | None
    evidence: dict[str, Any] | None
    rule: str  # its code in check_rules
    blocking: bool  # whether a problem of this rule stops the approval; else it is advice
    fixable: bool  # a problem that POST /ads/{ad_id}/fix can try to repair
    code: str | None  # names the message, for pages in another language; empty for checks from before P6-01
    values: dict[str, Any] | None  # what the message mentions


class WordsPlace(BaseModel):
    """Where one piece of the ad has its words, in percent of the picture."""

    piece: str  # headline, tagline, price, button, badge, contact, or "extra text 1", ...
    languages: list[Language]  # whose letters they have; a reader that knows only these reads best
    left: float
    top: float
    width: float
    height: float


class AdWordsRead(BaseModel):
    """Where to read the words back in the picture of the current version. What they should be is not said."""

    version_no: int
    words: list[WordsPlace]


class ReadWords(BaseModel):
    """What was read in one piece."""

    model_config = ConfigDict(extra="forbid")

    piece: str = Field(max_length=50)
    text: str = Field(max_length=2000)


class PictureReading(BaseModel):
    """What a browser read in the picture of an ad. The server decides whether these are the ad's words."""

    model_config = ConfigDict(extra="forbid")

    words: list[ReadWords] = Field(max_length=20)

    @field_validator("words")
    @classmethod
    def _once(cls, value: list[ReadWords]) -> list[ReadWords]:
        if len({one.piece for one in value}) < len(value):
            raise ValueError(say("form.piece_twice"))
        return value


class VerificationRead(BaseModel):
    """The latest check run for an ad: overall result, each check, and what is not checked."""

    ad_id: int
    result: str  # worst result of the checks
    current: bool  # False if the ad was edited after this check, so it must be run again
    checked_at: UtcDateTime
    checks: list[CheckRead]
    not_checked: list[str]  # what was not checked, said plainly
    not_checked_words: list[MessageWords] | None = None  # the same, for pages in another language
    can_ask_ai: bool = False  # an AI is set up and has not looked at this version: POST .../versions/{no}/opinion


class FixedCheckRead(CheckRead):
    """A problem that was repaired."""

    fixed_by: str  # "rules", or the AI that wrote the new words


class AdFixRead(BaseModel):
    """An ad after a repair. Without anything to repair it is the same version as before."""

    ad: AdRead
    verification: VerificationRead  # the check of the version the ad has now
    fixed: list[FixedCheckRead]
