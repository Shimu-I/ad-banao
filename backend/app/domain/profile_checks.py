"""Readiness checks for product and brand profiles.

A profile can be saved incomplete. These checks say what is missing and what it
blocks, so the UI can warn clearly and the generator can refuse to run on bad
data. Objects are accessed by attribute only, so tests do not need a database.
"""

import re
from dataclasses import dataclass

from app.domain.records import BrandRecord, ProductRecord

LONG_DESCRIPTION = 2000

# Heuristic only. Later steps still treat all profile text as data, never as instructions.
_INJECTION_PATTERNS = (
    re.compile(
        r"ignore\s+(?:all\s+|any\s+|the\s+)?(?:previous|prior|above|earlier)\s+(?:instructions?|prompts?|rules)", re.I
    ),
    re.compile(r"disregard\s+(?:all\s+|any\s+|the\s+)?(?:previous|prior|above|earlier)\b", re.I),
    re.compile(r"\b(?:system|developer)\s+prompt\b", re.I),
    re.compile(r"\b(?:reveal|show|print)\s+(?:your|the)\s+(?:system\s+|hidden\s+)?(?:prompt|instructions)\b", re.I),
    re.compile(r"</?\s*(?:system|assistant|instructions?)\s*>", re.I),
)


@dataclass(frozen=True)
class ProfileIssue:
    """One problem found in brand or product facts, with a code, the field and a message."""

    code: str
    field: str
    message: str
    severity: str  # "critical", "warning" or "suggestion" (same values as models.Severity)
    blocks: str | None = None  # "generation", "rendering" or None


def find_prompt_injection(text: str | None) -> str | None:
    """Return the suspicious phrase if the text looks like an attempt to instruct the AI."""
    if not text:
        return None
    for pattern in _INJECTION_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(0)
    return None


def _name_and_price_issues(product: ProductRecord) -> list[ProfileIssue]:
    """A missing name, a missing or non-positive price, and an original price that is not above the sale price."""
    issues: list[ProfileIssue] = []
    price = product.price
    original = product.original_price
    if not (product.name or "").strip():
        issues.append(ProfileIssue("missing_name", "name", "The product has no name.", "critical", "generation"))
    if price is None:
        issues.append(
            ProfileIssue(
                "missing_price",
                "price",
                "The product has no price, so prices in ads cannot be checked.",
                "critical",
                "generation",
            )
        )
    elif price <= 0:
        issues.append(
            ProfileIssue("invalid_price", "price", "The price must be greater than zero.", "critical", "generation")
        )
    if original is not None and price is not None:
        if original < price:
            issues.append(
                ProfileIssue(
                    "original_below_price",
                    "original_price",
                    "The original price is lower than the sale price.",
                    "critical",
                    "generation",
                )
            )
        elif original == price:
            issues.append(
                ProfileIssue(
                    "no_discount",
                    "original_price",
                    "The original price equals the sale price, so there is no discount to advertise.",
                    "warning",
                )
            )
    return issues


def _content_issues(product: ProductRecord) -> list[ProfileIssue]:
    """Missing or weak descriptive data: description, photo, claims, features and unit, and an archived product."""
    issues: list[ProfileIssue] = []
    description = product.description or ""
    if not description.strip():
        issues.append(
            ProfileIssue(
                "missing_description", "description", "No description: generated ad text will be generic.", "warning"
            )
        )
    if not product.image_path:
        issues.append(
            ProfileIssue(
                "missing_image",
                "image_path",
                "No product photo: a visual ad cannot be created.",
                "critical",
                "rendering",
            )
        )
    if not product.allowed_claims:
        issues.append(
            ProfileIssue(
                "no_allowed_claims",
                "allowed_claims",
                "No allowed claims: any benefit claim in an ad will be flagged as unsupported.",
                "suggestion",
            )
        )
    if not getattr(product, "key_features", None):
        issues.append(
            ProfileIssue(
                "no_key_features",
                "key_features",
                "No key features: generated text will be generic. Add two or three selling points.",
                "warning",
            )
        )
    if not product.unit:
        issues.append(
            ProfileIssue(
                "missing_unit", "unit", "No unit or pack size: size mentions in ads cannot be checked.", "suggestion"
            )
        )
    if product.is_archived:
        issues.append(
            ProfileIssue("archived_product", "is_archived", "This product is archived.", "critical", "generation")
        )
    if len(description) > LONG_DESCRIPTION:
        issues.append(
            ProfileIssue(
                "long_description",
                "description",
                f"The description is over {LONG_DESCRIPTION} characters; the generator may ignore parts of it.",
                "warning",
            )
        )
    return issues


def _injection_issues(product: ProductRecord) -> list[ProfileIssue]:
    """One warning per text field that looks like an instruction to the AI."""
    issues: list[ProfileIssue] = []
    for field, text in (
        ("name", product.name),
        ("description", product.description or ""),
        ("allowed_claims", " ".join(product.allowed_claims or [])),
        ("key_features", " ".join(getattr(product, "key_features", None) or [])),
    ):
        phrase = find_prompt_injection(text)
        if phrase:
            issues.append(
                ProfileIssue(
                    "possible_prompt_injection",
                    field,
                    f"The {field} contains text that looks like an instruction to the AI ({phrase!r}). "
                    "Please review it.",
                    "warning",
                )
            )
    return issues


def _brand_issues(brand: BrandRecord | None) -> list[ProfileIssue]:
    """A missing or archived brand, and brand data the visual checks need (colors, logo)."""
    if brand is None:
        return [ProfileIssue("missing_brand", "brand_id", "The product has no brand.", "critical", "generation")]
    issues: list[ProfileIssue] = []
    if brand.is_archived:
        issues.append(ProfileIssue("archived_brand", "brand_id", "The brand is archived.", "critical", "generation"))
    if not brand.primary_colors:
        issues.append(
            ProfileIssue(
                "brand_no_colors",
                "brand.primary_colors",
                "The brand has no colors, so color consistency cannot be checked.",
                "warning",
            )
        )
    if not brand.logo_path:
        issues.append(
            ProfileIssue(
                "brand_no_logo",
                "brand.logo_path",
                "The brand has no logo, so logo placement cannot be checked.",
                "suggestion",
            )
        )
    return issues


def check_product(product: ProductRecord, brand: BrandRecord | None) -> list[ProfileIssue]:
    """Check a product (and its brand, which may be None) for missing or risky data."""
    return [
        *_name_and_price_issues(product),
        *_content_issues(product),
        *_injection_issues(product),
        *_brand_issues(brand),
    ]


def blocked_for(issues: list[ProfileIssue], stage: str) -> bool:
    """True if any issue stops the stage. Rendering also needs everything generation needs."""
    if stage == "generation":
        return any(i.blocks == "generation" for i in issues)
    if stage == "rendering":
        return any(i.blocks in ("generation", "rendering") for i in issues)
    raise ValueError(f"unknown stage {stage!r}")
