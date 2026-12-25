"""Brands, products and ads, always read through their workspace: another's row looks exactly like a missing one.

Each `get` and `list_page` fills the relationships the response needs (`ad.product`, `product.brand`) from the same
rows, so a list never loads them row by row (REG-007, IT-REPO-001). A list of brands or products adds one statement for
each table of its details, however long the list is.
"""

from sqlalchemy import Select, func, select
from sqlalchemy.orm import contains_eager, joinedload, selectinload
from sqlalchemy.orm.interfaces import ORMOption

from app.db.models import Ad, Brand, File, Product, ProductImage
from app.repositories.base import TenantRepository


def brand_details() -> list[ORMOption]:
    """Load the colours and logo together with the brands."""
    return [selectinload(Brand.colors), joinedload(Brand.logo_file)]


def product_details() -> list[ORMOption]:
    """Load the pictures, features, claims and specs together with the products."""
    lists = (Product.features, Product.claims, Product.spec_rows)
    return [selectinload(Product.images).joinedload(ProductImage.file), *(selectinload(one) for one in lists)]


class BrandRepository(TenantRepository[Brand]):
    """A workspace's brands."""

    def get(self, workspace_id: int, brand_id: int, *, lock: bool = False) -> Brand | None:
        """The brand if it is in this workspace, else None; `lock` as for a product."""
        stmt = select(Brand).where(Brand.id == brand_id, Brand.workspace_id == workspace_id)
        return self.session.scalar(stmt.with_for_update() if lock else stmt)

    def list_page(self, workspace_id: int, *, include_archived: bool, after: int | None, limit: int) -> list[Brand]:
        """The workspace's brands in creation order from after that id, archived ones only when asked."""
        stmt = select(Brand).options(*brand_details()).where(Brand.workspace_id == workspace_id)
        stmt = stmt.order_by(Brand.id).limit(limit)
        if after is not None:
            stmt = stmt.where(Brand.id > after)
        if not include_archived:
            stmt = stmt.where(Brand.archived_at.is_(None))
        return list(self.session.scalars(stmt))

    def name_taken(self, workspace_id: int, name: str, *, exclude_id: int | None = None) -> bool:
        """Whether another active brand of this workspace already has this name, ignoring case."""
        stmt = select(Brand.id).where(
            Brand.workspace_id == workspace_id, func.lower(Brand.name) == func.lower(name), Brand.archived_at.is_(None)
        )
        if exclude_id is not None:
            stmt = stmt.where(Brand.id != exclude_id)
        return self.session.scalar(stmt.limit(1)) is not None


class ProductRepository(TenantRepository[Product]):
    """A workspace's products, each with its brand loaded."""

    @staticmethod
    def _within(workspace_id: int) -> Select[Product]:
        return (
            select(Product)
            .join(Product.brand)
            .options(contains_eager(Product.brand))
            .where(Product.workspace_id == workspace_id)
        )

    def get(self, workspace_id: int, product_id: int, *, lock: bool = False) -> Product | None:
        """The product and its brand if it is in this workspace, else None.

        With `lock`, a second request that locks the same row waits until this one is done. Without it, two changes of
        one list at the same moment would leave a mixture, because its items are rows of their own.
        """
        stmt = self._within(workspace_id).where(Product.id == product_id)
        return self.session.scalar(stmt.with_for_update(of=Product) if lock else stmt)

    def list_page(
        self, workspace_id: int, *, brand_id: int | None, include_archived: bool, after: int | None, limit: int
    ) -> list[Product]:
        """The workspace's products in creation order from after that id, for one brand when brand_id is given."""
        stmt = self._within(workspace_id).options(*product_details()).order_by(Product.id).limit(limit)
        if after is not None:
            stmt = stmt.where(Product.id > after)
        if brand_id is not None:
            stmt = stmt.where(Product.brand_id == brand_id)
        if not include_archived:
            stmt = stmt.where(Product.archived_at.is_(None))
        return list(self.session.scalars(stmt))

    def name_taken(self, workspace_id: int, brand_id: int, name: str, *, exclude_id: int | None = None) -> bool:
        """Whether another active product of this brand already has this name, ignoring case."""
        stmt = select(Product.id).where(
            Product.workspace_id == workspace_id,
            Product.brand_id == brand_id,
            func.lower(Product.name) == func.lower(name),
            Product.archived_at.is_(None),
        )
        if exclude_id is not None:
            stmt = stmt.where(Product.id != exclude_id)
        return self.session.scalar(stmt.limit(1)) is not None

    def with_same_photo(
        self, workspace_id: int, brand_id: int, image_sha256: str, *, exclude_id: int
    ) -> Product | None:
        """Another active product of this brand whose photo has this hash, if any."""
        return self.session.scalar(
            select(Product)
            .join(Product.images)
            .join(ProductImage.file)
            .where(
                Product.workspace_id == workspace_id,
                Product.brand_id == brand_id,
                File.sha256 == image_sha256,
                ProductImage.is_primary,
                Product.id != exclude_id,
                Product.archived_at.is_(None),
            )
            .limit(1)
        )


class AdRepository(TenantRepository[Ad]):
    """A workspace's ads, each with its product and brand loaded."""

    @staticmethod
    def _within(workspace_id: int) -> Select[Ad]:
        return (
            select(Ad)
            .join(Ad.product)
            .join(Product.brand)
            .options(contains_eager(Ad.product).contains_eager(Product.brand))
            .where(Ad.workspace_id == workspace_id)
        )

    def get(self, workspace_id: int, ad_id: int) -> Ad | None:
        """The ad with its product and brand if it is in this workspace, else None."""
        return self.session.scalar(self._within(workspace_id).where(Ad.id == ad_id))

    def list_page(self, workspace_id: int, *, product_id: int | None, before: int | None, limit: int) -> list[Ad]:
        """The workspace's ads older than `before`, newest first, for one product when product_id is given."""
        stmt = self._within(workspace_id).order_by(Ad.id.desc()).limit(limit)
        if before is not None:
            stmt = stmt.where(Ad.id < before)
        if product_id is not None:
            stmt = stmt.where(Ad.product_id == product_id)
        return list(self.session.scalars(stmt))
