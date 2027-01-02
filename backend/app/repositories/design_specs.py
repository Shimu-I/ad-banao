"""The designs planned for the briefs of a workspace (P5-10) and the ads drawn for them (P5-15)."""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.db.models import AdVariant, AdVersion, Brief, DesignSpecRecord, File
from app.repositories.base import TenantRepository


class DesignSpecRepository(TenantRepository[DesignSpecRecord]):
    """A workspace's designs. They never change: a new plan adds one."""

    def latest_drawn(self, workspace_id: int, brief_id: int, since: datetime) -> DesignSpecRecord | None:
        """The newest design of a brief made after this moment that has its variants."""
        return self.session.scalars(
            select(DesignSpecRecord)
            .options(selectinload(DesignSpecRecord.variants))
            .where(
                DesignSpecRecord.workspace_id == workspace_id,
                DesignSpecRecord.brief_id == brief_id,
                DesignSpecRecord.created_at > since,
                DesignSpecRecord.variants.any(),
            )
            .order_by(DesignSpecRecord.id.desc())
            .limit(1)
        ).one_or_none()

    def variant(
        self, workspace_id: int, design_id: int, number: int, since: datetime, *, lock: bool = False
    ) -> AdVariant | None:
        """One variant made after this moment, with its design and pictures.

        Args:
            workspace_id: The workspace.
            design_id: The design.
            number: Which variant, from 1.
            since: Older ones count as thrown away.
            lock: Hold the row until the transaction ends, so two requests cannot pick it at once.
        """
        wanted = (
            select(AdVariant)
            .options(joinedload(AdVariant.design).joinedload(DesignSpecRecord.brief).joinedload(Brief.product))
            .options(joinedload(AdVariant.picture))
            .where(
                AdVariant.workspace_id == workspace_id,
                AdVariant.design_spec_id == design_id,
                AdVariant.number == number,
                AdVariant.created_at > since,
            )
        )
        if lock:
            wanted = wanted.with_for_update(of=AdVariant).execution_options(populate_existing=True)
        return self.session.scalars(wanted).one_or_none()

    def brief_of(self, workspace_id: int, design_id: int) -> Brief | None:
        """The brief a design was planned for."""
        return self.session.scalar(
            select(Brief)
            .join(DesignSpecRecord, DesignSpecRecord.brief_id == Brief.id)
            .where(DesignSpecRecord.workspace_id == workspace_id, DesignSpecRecord.id == design_id)
        )


@dataclass(frozen=True)
class Discarded:
    """What a run of the clean-up deleted, and the files that were only seen there."""

    designs: int
    variants: int
    files: Collection[File]


class OldVariantRepository:
    """Deletes suggestions that nobody can pick any more, in all workspaces."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        self.session = session

    def discard(self, before: datetime) -> Discarded:
        """Delete the variants made before this moment, and the designs from then that no version of an ad names."""
        old = select(AdVariant.picture_file_id, AdVariant.background_file_id).where(AdVariant.created_at < before)
        rows = self.session.execute(old).all()
        self.session.execute(delete(AdVariant).where(AdVariant.created_at < before))
        used = select(AdVersion.id).where(AdVersion.design_spec_id == DesignSpecRecord.id)
        unused = delete(DesignSpecRecord).where(DesignSpecRecord.created_at < before, ~used.exists())
        gone = self.session.scalars(unused.returning(DesignSpecRecord.id)).all()
        ids = {file_id for row in rows for file_id in row if file_id is not None}
        files = self.session.scalars(select(File).where(File.id.in_(ids))).all()
        return Discarded(len(gone), len(rows), files)
