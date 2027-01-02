"""The 50 briefs of backend/tests/evaluation/briefs.jsonl, as scripts/evaluate.py uses them (P5-09)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.domain.catalog import Currency

BRIEFS = Path(__file__).resolve().parents[1] / "backend" / "tests" / "evaluation" / "briefs.jsonl"
PHOTO_KEY = "products/photo.jpg"


@dataclass(frozen=True)
class Product:
    """A product of the set, with the attributes that the app reads from a stored one."""

    name: str
    price: Decimal
    original_price: Decimal | None
    unit: str
    key_features: tuple[str, ...]
    allowed_claims: tuple[str, ...]
    id: int = 1
    description: str | None = None
    currency: str = Currency.BDT
    specs: Mapping[str, Any] = field(default_factory=dict)
    image_path: str = PHOTO_KEY
    is_archived: bool = False


@dataclass(frozen=True)
class Brand:
    """The shop of a product of the set."""

    name: str
    logo_path: str | None = None
    primary_colors: tuple[str, ...] = ()
    is_archived: bool = False


@dataclass(frozen=True)
class Case:
    """One brief of the set.

    Attributes:
        id: Its name in the results.
        words: How the seller asks for the ad.
        said: What the words say, by the names of the brief's form; prices as text.
        brief: The filled-in form, without the product.
        product: What is sold.
        brand: The shop.
    """

    id: str
    words: str
    said: dict[str, str]
    brief: dict[str, str]
    product: Product
    brand: Brand


def load_cases(path: Path = BRIEFS) -> list[Case]:
    """The briefs of the set, in the order of the file."""
    return [_case(json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _case(row: dict[str, Any]) -> Case:
    facts = row["product"]
    product = Product(
        name=facts["name"],
        price=Decimal(facts["price"]),
        original_price=Decimal(facts["original_price"]) if facts["original_price"] else None,
        unit=facts["unit"],
        key_features=tuple(facts["key_features"]),
        allowed_claims=tuple(facts["allowed_claims"]),
    )
    return Case(row["id"], row["words"], row["said"], row["brief"], product, Brand(facts["brand"]))
