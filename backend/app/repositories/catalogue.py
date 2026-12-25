"""Brands, products and ads, always read through their owner: another user's row looks exactly like a missing one.

Each `get_owned` and `list_owned` is one statement: it joins up to the brand for the owner check and fills the
relationships the response needs (`ad.product`, `product.brand`) from the same rows, so a list never loads them row by
row (REG-007, IT-REPO-001). Tenant scoping by workspace replaces the owner check in P3-03.
"""

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, contains_eager

from app.db.models import Ad, Brand, Product
from app.repositories.base import Repository


class BrandRepository(Repository[Brand]):
    """A user's brands."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, Brand)

    def get_owned(self, user_id: int, brand_id: int) -> Brand | None:
        """The brand if this user owns it, else None."""
        return self.session.scalar(select(Brand).where(Brand.id == brand_id, Brand.user_id == user_id))

    def list_owned(self, user_id: int, *, include_archived: bool, after: int | None, limit: int) -> list[Brand]:
        """The user's brands in creation order from after that id, archived ones only when asked."""
        stmt = select(Brand).where(Brand.user_id == user_id).order_by(Brand.id).limit(limit)
        if after is not None:
            stmt = stmt.where(Brand.id > after)
        if not include_archived:
            stmt = stmt.where(Brand.is_archived.is_(False))
        return list(self.session.scalars(stmt))

    def name_taken(self, user_id: int, name: str, *, exclude_id: int | None = None) -> bool:
        """Whether another active brand of this user already has this name, ignoring case."""
        stmt = select(Brand.id).where(
            Brand.user_id == user_id, func.lower(Brand.name) == name.lower(), Brand.is_archived.is_(False)
        )
        if exclude_id is not None:
            stmt = stmt.where(Brand.id != exclude_id)
        return self.session.scalar(stmt.limit(1)) is not None


class ProductRepository(Repository[Product]):
    """A user's products, each with its brand loaded."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, Product)

    @staticmethod
    def _owned(user_id: int) -> Select[Product]:
        return (
            select(Product).join(Product.brand).options(contains_eager(Product.brand)).where(Brand.user_id == user_id)
        )

    def get_owned(self, user_id: int, product_id: int) -> Product | None:
        """The product and its brand if this user owns the brand, else None."""
        return self.session.scalar(self._owned(user_id).where(Product.id == product_id))

    def list_owned(
        self, user_id: int, *, brand_id: int | None, include_archived: bool, after: int | None, limit: int
    ) -> list[Product]:
        """The user's products in creation order from after that id, for one brand when brand_id is given."""
        stmt = self._owned(user_id).order_by(Product.id).limit(limit)
        if after is not None:
            stmt = stmt.where(Product.id > after)
        if brand_id is not None:
            stmt = stmt.where(Product.brand_id == brand_id)
        if not include_archived:
            stmt = stmt.where(Product.is_archived.is_(False))
        return list(self.session.scalars(stmt))

    def name_taken(self, brand_id: int, name: str, *, exclude_id: int | None = None) -> bool:
        """Whether another active product of this brand already has this name, ignoring case."""
        stmt = select(Product.id).where(
            Product.brand_id == brand_id, func.lower(Product.name) == name.lower(), Product.is_archived.is_(False)
        )
        if exclude_id is not None:
            stmt = stmt.where(Product.id != exclude_id)
        return self.session.scalar(stmt.limit(1)) is not None

    def with_same_photo(self, brand_id: int, image_sha256: str, *, exclude_id: int) -> Product | None:
        """Another active product of this brand whose photo has this hash, if any."""
        return self.session.scalar(
            select(Product)
            .where(
                Product.brand_id == brand_id,
                Product.image_sha256 == image_sha256,
                Product.id != exclude_id,
                Product.is_archived.is_(False),
            )
            .limit(1)
        )


class AdRepository(Repository[Ad]):
    """A user's ads, each with its product and brand loaded."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, Ad)

    @staticmethod
    def _owned(user_id: int) -> Select[Ad]:
        return (
            select(Ad)
            .join(Ad.product)
            .join(Product.brand)
            .options(contains_eager(Ad.product).contains_eager(Product.brand))
            .where(Brand.user_id == user_id)
        )

    def get_owned(self, user_id: int, ad_id: int) -> Ad | None:
        """The ad with its product and brand if this user owns it, else None."""
        return self.session.scalar(self._owned(user_id).where(Ad.id == ad_id))

    def list_owned(self, user_id: int, *, product_id: int | None, before: int | None, limit: int) -> list[Ad]:
        """The user's ads older than `before`, newest first, for one product when product_id is given; one statement."""
        stmt = self._owned(user_id).order_by(Ad.id.desc()).limit(limit)
        if before is not None:
            stmt = stmt.where(Ad.id < before)
        if product_id is not None:
            stmt = stmt.where(Ad.product_id == product_id)
        return list(self.session.scalars(stmt))
