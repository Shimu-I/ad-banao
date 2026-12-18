"""What the domain reads from stored records, as Protocols.

The domain layer may not import the database models (app.db) or the storage adapters (app.storage). These
Protocols name the attributes and methods it relies on; the SQLAlchemy models and every storage backend match
them structurally, so the domain is typed without depending on either.
"""

from decimal import Decimal
from typing import Any, Protocol


class ProductRecord(Protocol):
    """The product attributes the domain reads (matches app.db.models.Product)."""

    @property
    def id(self) -> int:
        """Database id."""
        ...

    @property
    def name(self) -> str:
        """Product name as the user typed it."""
        ...

    @property
    def description(self) -> str | None:
        """Free-text description, if any."""
        ...

    @property
    def price(self) -> Decimal | None:
        """Current price; never changed by AI."""
        ...

    @property
    def original_price(self) -> Decimal | None:
        """Price before a discount, if any."""
        ...

    @property
    def currency(self) -> str:
        """ISO currency code, e.g. BDT."""
        ...

    @property
    def unit(self) -> str | None:
        """Canonical unit text, e.g. "500 g"."""
        ...

    @property
    def specs(self) -> dict[str, Any]:
        """Specification name to value."""
        ...

    @property
    def allowed_claims(self) -> list[str]:
        """Claims the user allows the ad to make."""
        ...

    @property
    def image_path(self) -> str | None:
        """Storage key of the original product photo."""
        ...

    @property
    def is_archived(self) -> bool:
        """True once the user archived the product."""
        ...


class BrandRecord(Protocol):
    """The brand attributes the domain reads (matches app.db.models.Brand)."""

    @property
    def name(self) -> str:
        """Brand name."""
        ...

    @property
    def logo_path(self) -> str | None:
        """Storage key of the logo, if any."""
        ...

    @property
    def primary_colors(self) -> list[str]:
        """Brand colours as hex codes."""
        ...

    @property
    def is_archived(self) -> bool:
        """True once the user archived the brand."""
        ...


class BlobStore(Protocol):
    """Byte storage the domain uses (matches every backend in app.storage)."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        """Store bytes under a key."""
        ...

    def get(self, key: str) -> bytes | None:
        """Return the bytes for a key, or None when there are none."""
        ...

    def exists(self, key: str) -> bool:
        """True when the key holds bytes."""
        ...
