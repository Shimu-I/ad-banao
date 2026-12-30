"""Audiences and briefs, always read through their workspace (see app.repositories.catalogue)."""

from sqlalchemy import Select, func, select
from sqlalchemy.orm import contains_eager

from app.db.models import Audience, Brief, Product
from app.repositories.base import TenantRepository

MAX_NAMES = 1000


class AudienceRepository(TenantRepository[Audience]):
    """A workspace's audiences."""

    def get(self, workspace_id: int, audience_id: int, *, lock: bool = False) -> Audience | None:
        """The audience if it is in this workspace, else None; with `lock`, a second change waits for this one."""
        stmt = select(Audience).where(Audience.id == audience_id, Audience.workspace_id == workspace_id)
        return self.session.scalar(stmt.with_for_update() if lock else stmt)

    def list_page(self, workspace_id: int, *, include_archived: bool, after: int | None, limit: int) -> list[Audience]:
        """The workspace's audiences in creation order from after that id, archived ones only when asked."""
        stmt = select(Audience).where(Audience.workspace_id == workspace_id).order_by(Audience.id).limit(limit)
        if after is not None:
            stmt = stmt.where(Audience.id > after)
        if not include_archived:
            stmt = stmt.where(Audience.archived_at.is_(None))
        return list(self.session.scalars(stmt))

    def name_taken(self, workspace_id: int, name: str, *, exclude_id: int | None = None) -> bool:
        """Whether another active audience of this workspace already has this name, ignoring case."""
        stmt = select(Audience.id).where(
            Audience.workspace_id == workspace_id,
            func.lower(Audience.name) == func.lower(name),
            Audience.archived_at.is_(None),
        )
        if exclude_id is not None:
            stmt = stmt.where(Audience.id != exclude_id)
        return self.session.scalar(stmt.limit(1)) is not None

    def names(self, workspace_id: int) -> list[tuple[int, str]]:
        """Id and name of the newest active audiences, to find them in a text."""
        stmt = select(Audience.id, Audience.name).where(
            Audience.workspace_id == workspace_id, Audience.archived_at.is_(None)
        )
        return [
            (row_id, name) for row_id, name in self.session.execute(stmt.order_by(Audience.id.desc()).limit(MAX_NAMES))
        ]


class BriefRepository(TenantRepository[Brief]):
    """A workspace's briefs, each with its product loaded."""

    @staticmethod
    def _within(workspace_id: int) -> Select[Brief]:
        joined = select(Brief).join(Brief.product).options(contains_eager(Brief.product))
        return joined.where(Brief.workspace_id == workspace_id)

    def get(self, workspace_id: int, brief_id: int, *, lock: bool = False) -> Brief | None:
        """The brief and its product if it is in this workspace, else None; `lock` as for an audience."""
        stmt = self._within(workspace_id).where(Brief.id == brief_id)
        return self.session.scalar(stmt.with_for_update(of=Brief) if lock else stmt)

    def list_page(
        self, workspace_id: int, *, product_id: int | None, include_archived: bool, after: int | None, limit: int
    ) -> list[Brief]:
        """The workspace's briefs in creation order from after that id, for one product when product_id is given."""
        stmt = self._within(workspace_id).order_by(Brief.id).limit(limit)
        if after is not None:
            stmt = stmt.where(Brief.id > after)
        if product_id is not None:
            stmt = stmt.where(Brief.product_id == product_id)
        if not include_archived:
            stmt = stmt.where(Brief.archived_at.is_(None))
        return list(self.session.scalars(stmt))

    def product_names(self, workspace_id: int) -> list[tuple[int, str]]:
        """Id and name of the newest active products, to find them in a text."""
        stmt = select(Product.id, Product.name).where(
            Product.workspace_id == workspace_id, Product.archived_at.is_(None)
        )
        return [
            (row_id, name) for row_id, name in self.session.execute(stmt.order_by(Product.id.desc()).limit(MAX_NAMES))
        ]
