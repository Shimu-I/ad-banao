"""Request and response schemas for brands and products.

Only depends on pydantic and app.domain, so it can be tested without a database.
Input is normalized on the way in: hex colors, prices ("৳1,299" -> 1299.00 BDT) and
units ("0.5kg" -> "500 g") and WhatsApp numbers ("01711-223344" -> "+8801711223344").
Ambiguous input is rejected with a clear message.
"""

import re
from decimal import Decimal
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.catalog import BrandTrait, TypePairId
from app.domain.normalize import NormalizationError, parse_price, parse_unit, parse_whatsapp, price_pair_problem
from app.domain.sentences import say
from app.schemas.pagination import CursorPage, CursorQuery
from app.schemas.types import DbId, UtcDateTime
from app.schemas.words import MessageWords

SUPPORTED_CURRENCIES = ("BDT", "USD", "EUR", "GBP", "INR")
DEFAULT_CURRENCY = "BDT"
MAX_PRICE = Decimal("9999999999.99")  # fits Numeric(12, 2)

_HEX_COLOR = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_SHORT_HEX_DIGITS = 3
MAX_BRAND_NAME = 200
MAX_COLORS = 12
MAX_TRAITS = 3
MAX_PHRASES = 20
MAX_PHRASE = 100
MAX_PRODUCT_NAME = 300
MAX_SPECS = 50
MAX_SPEC_NAME = 100
MAX_SPEC_VALUE = 500


# ---------------------------------------------------------------- helpers


def normalize_hex_color(value: str) -> str:
    """Return the colour as #RRGGBB in upper case, or raise ValueError."""
    match = _HEX_COLOR.match(value.strip())
    if not match:
        raise ValueError(say("form.not_a_colour", written=value))
    digits = match.group(1).upper()
    if len(digits) == _SHORT_HEX_DIGITS:
        digits = "".join(ch * 2 for ch in digits)
    return "#" + digits


def clean_texts(values: list[str], *, max_items: int, max_length: int, label: str) -> list[str]:
    """Strip, drop blanks, remove case-insensitive duplicates, keep order."""
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in values:
        item = raw.strip()
        if not item:
            continue
        if len(item) > max_length:
            raise ValueError(say("form.item_too_long", label=label, most=max_length))
        key = item.casefold()
        if key not in seen:
            seen.add(key)
            cleaned.append(item)
    if len(cleaned) > max_items:
        raise ValueError(say("form.too_many_items", most=max_items, label=label))
    return cleaned


def _normalize_money(data: object, default_currency: str | None) -> object:
    """Parse price strings and settle the currency before field validation runs."""
    if not isinstance(data, dict):
        return data
    data = dict(data)
    explicit = data.get("currency")
    if explicit is not None and not isinstance(explicit, str):
        raise ValueError(say("form.currency_not_text"))  # REG-015: a list here used to crash the set below
    if isinstance(explicit, str):
        explicit = explicit.strip().upper() or None

    currencies: set[str] = set()
    for key in ("price", "original_price"):
        value = data.get(key)
        if value is None:
            continue
        try:
            parsed = parse_price(value)
        except NormalizationError as exc:
            raise ValueError(say("form.field_problem", field=key, problem=str(exc))) from exc
        if not parsed.is_exact:
            label = (parsed.qualifier or "").replace("_", " ")
            raise ValueError(say("form.price_not_exact", field=key, label=label))
        if parsed.currency:
            currencies.add(parsed.currency)
        data[key] = parsed.amount
    if explicit:
        currencies.add(explicit)

    if len(currencies) > 1:
        raise ValueError(say("form.currency_conflict", names=", ".join(sorted(currencies))))
    if currencies:
        data["currency"] = next(iter(currencies))
    elif default_currency:
        data["currency"] = default_currency
    return data


# ----------------------------------------------------------------- brands


class _BrandFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    primary_colors: list[str] | None = None
    secondary_colors: list[str] | None = None
    fonts: list[str] | None = None
    tone_notes: str | None = Field(default=None, max_length=2000)
    vision: str | None = Field(default=None, max_length=300)
    style_text: str | None = Field(default=None, max_length=500)
    traits: list[BrandTrait] | None = None
    type_pair: TypePairId | None = None
    words_always: list[str] | None = None
    words_never: list[str] | None = None
    whatsapp: str | None = Field(default=None, max_length=40)
    page_name: str | None = Field(default=None, max_length=100)
    delivery_area: str | None = Field(default=None, max_length=200)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str:
        if value is None or not value.strip():
            raise ValueError(say("form.name_blank"))
        value = value.strip()
        if len(value) > MAX_BRAND_NAME:
            raise ValueError(say("form.name_too_long", most=MAX_BRAND_NAME))
        return value

    @field_validator("primary_colors", "secondary_colors")
    @classmethod
    def _colors(cls, value: list[str] | None) -> list[str]:
        if value is None:
            raise ValueError(say("form.null_list"))
        colors = list(dict.fromkeys(normalize_hex_color(item) for item in value))
        if len(colors) > MAX_COLORS:
            raise ValueError(say("form.too_many_colours", most=MAX_COLORS))
        return colors

    @field_validator("fonts")
    @classmethod
    def _fonts(cls, value: list[str] | None) -> list[str]:
        if value is None:
            raise ValueError(say("form.null_list"))
        return clean_texts(value, max_items=10, max_length=100, label="font")

    @field_validator("tone_notes", "vision", "style_text", "page_name", "delivery_area")
    @classmethod
    def _free_text(cls, value: str | None) -> str | None:
        return (value.strip() or None) if value is not None else None

    @field_validator("traits")
    @classmethod
    def _traits(cls, value: list[BrandTrait] | None) -> list[BrandTrait]:
        if value is None:
            raise ValueError(say("form.null_list"))
        traits = list(dict.fromkeys(value))
        if len(traits) > MAX_TRAITS:
            raise ValueError(say("form.too_many_traits", most=MAX_TRAITS))
        return traits

    @field_validator("words_always", "words_never")
    @classmethod
    def _phrases(cls, value: list[str] | None) -> list[str]:
        if value is None:
            raise ValueError(say("form.null_list"))
        in_one_line = [" ".join(phrase.split()) for phrase in value]
        return clean_texts(in_one_line, max_items=MAX_PHRASES, max_length=MAX_PHRASE, label="phrase")

    @field_validator("whatsapp")
    @classmethod
    def _whatsapp(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            return parse_whatsapp(value)
        except NormalizationError as exc:
            raise ValueError(str(exc)) from exc


class BrandCreate(_BrandFields):
    """The brand creation form."""

    name: str = Field(min_length=1, max_length=200)
    primary_colors: list[str] = Field(default_factory=list)
    secondary_colors: list[str] = Field(default_factory=list)
    fonts: list[str] = Field(default_factory=list)
    traits: list[BrandTrait] = Field(default_factory=list)
    words_always: list[str] = Field(default_factory=list)
    words_never: list[str] = Field(default_factory=list)


class BrandUpdate(_BrandFields):
    """Only fields that are sent are changed."""


class BrandRead(BaseModel):
    """A brand as the API returns it; `palette` is made from its colours: the first five, the main ones first."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    primary_colors: list[str]
    secondary_colors: list[str]
    palette: list[str]
    fonts: list[str]
    type_pair: TypePairId | None
    logo_path: str | None
    tone_notes: str | None
    vision: str | None
    style_text: str | None
    traits: list[BrandTrait]
    words_always: list[str]
    words_never: list[str]
    whatsapp: str | None
    page_name: str | None
    delivery_area: str | None
    is_archived: bool
    created_at: UtcDateTime
    updated_at: UtcDateTime


# --------------------------------------------------------------- products


class _ProductFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    description: str | None = Field(default=None, max_length=5000)
    price: Decimal | None = None
    original_price: Decimal | None = None
    currency: str | None = None
    unit: str | None = None
    specs: dict[str, str | int | float | bool] | None = None
    allowed_claims: list[str] | None = None
    key_features: list[str] | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str:
        if value is None or not value.strip():
            raise ValueError(say("form.name_blank"))
        value = value.strip()
        if len(value) > MAX_PRODUCT_NAME:
            raise ValueError(say("form.name_too_long", most=MAX_PRODUCT_NAME))
        return value

    @field_validator("description")
    @classmethod
    def _description(cls, value: str | None) -> str | None:
        return (value.strip() or None) if value is not None else None

    @field_validator("price", "original_price")
    @classmethod
    def _amount(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and not (0 < value <= MAX_PRICE):
            raise ValueError(say("form.not_above_zero"))
        return value

    @field_validator("currency")
    @classmethod
    def _currency(cls, value: str | None) -> str:
        if value is None:
            raise ValueError(say("form.currency_null"))
        value = value.strip().upper()
        if value not in SUPPORTED_CURRENCIES:
            raise ValueError(say("form.currency_unknown", choices=", ".join(SUPPORTED_CURRENCIES)))
        return value

    @field_validator("unit")
    @classmethod
    def _unit(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            return parse_unit(value).canonical()
        except NormalizationError as exc:
            raise ValueError(str(exc)) from exc

    @field_validator("specs")
    @classmethod
    def _specs(cls, value: dict[str, Any] | None) -> dict[str, Any]:
        if value is None:
            raise ValueError(say("form.null_object"))
        if len(value) > MAX_SPECS:
            raise ValueError(say("form.too_many_specs", most=MAX_SPECS))
        for key, item in value.items():
            if not key.strip() or len(key) > MAX_SPEC_NAME:
                raise ValueError(say("form.spec_name_length", most=MAX_SPEC_NAME))
            if isinstance(item, str) and len(item) > MAX_SPEC_VALUE:
                raise ValueError(say("form.spec_value_too_long", most=MAX_SPEC_VALUE))
        return value

    @field_validator("allowed_claims")
    @classmethod
    def _claims(cls, value: list[str] | None) -> list[str]:
        if value is None:
            raise ValueError(say("form.null_list"))
        return clean_texts(value, max_items=50, max_length=300, label="claim")

    @field_validator("key_features")
    @classmethod
    def _features(cls, value: list[str] | None) -> list[str]:
        if value is None:
            raise ValueError(say("form.null_list"))
        return clean_texts(value, max_items=20, max_length=200, label="feature")

    @model_validator(mode="after")
    def _price_pair(self) -> Self:
        problem = price_pair_problem(self.price, self.original_price)
        if problem:
            raise ValueError(problem)
        return self


class ProductCreate(_ProductFields):
    """The product creation form."""

    brand_id: DbId
    name: str = Field(min_length=1, max_length=300)
    currency: str = DEFAULT_CURRENCY
    specs: dict[str, str | int | float | bool] = Field(default_factory=dict)
    allowed_claims: list[str] = Field(default_factory=list)
    key_features: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _money(cls, data: object) -> object:
        return _normalize_money(data, DEFAULT_CURRENCY)


class ProductUpdate(_ProductFields):
    """Only fields that are sent are changed.

    A price with a currency symbol (for example "$12.99") also sets the currency, because the user typed it.
    """

    @model_validator(mode="before")
    @classmethod
    def _money(cls, data: object) -> object:
        return _normalize_money(data, None)


class ProductRead(BaseModel):
    """A product as the API returns it; prices as strings with two decimals."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    brand_id: int
    name: str
    description: str | None
    price: Decimal | None
    original_price: Decimal | None
    currency: str
    unit: str | None
    specs: dict[str, Any]
    allowed_claims: list[str]
    key_features: list[str]
    image_path: str | None
    image_sha256: str | None
    has_cutout: bool  # the photo without its background: GET /products/{id}/cutout
    is_archived: bool
    created_at: UtcDateTime
    updated_at: UtcDateTime


# ------------------------------------------------------- other responses


class ImageWarningRead(BaseModel):
    """A note about an accepted image."""

    code: str
    message: str
    words: MessageWords | None = None


class ProductImageResult(BaseModel):
    """The result of a product photo upload."""

    product: ProductRead
    warnings: list[ImageWarningRead]


class BrandLogoResult(BaseModel):
    """The result of a brand logo upload."""

    brand: BrandRead
    warnings: list[ImageWarningRead]


class LogoColorsRead(BaseModel):
    """The colours found in a logo, the most common first; empty when all of it is transparent."""

    colors: list[str]


class ReadinessIssue(BaseModel):
    """One missing or doubtful fact."""

    code: str
    field: str
    message: str
    severity: str
    blocks: str | None
    words: MessageWords | None = None


class Readiness(BaseModel):
    """Whether a product has what an ad needs, and what is missing."""

    can_generate: bool
    can_render: bool
    issues: list[ReadinessIssue]


class GroundingIssueRead(BaseModel):
    """One place where generated text strays from the facts."""

    code: str
    field: str
    message: str
    found: str
    words: MessageWords | None = None


class GeneratedCopyRead(BaseModel):
    """Generated ad words, their source and any warnings."""

    description: str
    headline: str
    tagline: str
    cta: str
    source: str  # "gemini", "groq" or "basic"
    language: str
    warnings: list[str]
    issues: list[GroundingIssueRead]  # problems found in attempts that were rejected


class GenerateCopyRequest(BaseModel):
    """Which language to write the ad words in."""

    model_config = ConfigDict(extra="forbid")

    language: str = "en"

    @field_validator("language")
    @classmethod
    def _language(cls, value: str) -> str:
        if value not in ("en", "bn"):
            raise ValueError(say("form.language_unknown"))
        return value


class BrandListQuery(CursorQuery):
    """Which of the user's brands to list."""

    include_archived: bool = False


class BrandPage(CursorPage[BrandRead]):
    """One page of the user's brands, in creation order."""


class ProductListQuery(CursorQuery):
    """Which of the user's products to list."""

    brand_id: DbId | None = None
    include_archived: bool = False


class ProductPage(CursorPage[ProductRead]):
    """One page of the user's products, in creation order."""
