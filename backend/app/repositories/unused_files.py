"""Which stored pictures nothing uses: marking one that was replaced, and the clean-up across all workspaces."""

from collections.abc import Collection
from datetime import datetime

from sqlalchemy import ColumnElement, Select, String, and_, cast, delete, select, update
from sqlalchemy.orm import Session

from app.db.models import AdRender, AdVariant, AdVersion, Brand, File, ProductImage, User


def ads_naming(key: str) -> Select[int]:
    """The ad versions that show this picture.

    A scene names its photo, logo and background by key; some of those have no row in files (code before P3-05).
    """
    return select(AdVersion.id).where(cast(AdVersion.scene, String).like(f"%{key}%"))


class UnusedFileRepository:
    """Finds and deletes rows of files that were marked as deleted, and says which keys are still named."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        self.session = session

    def mark_if_unused(self, file: File, now: datetime) -> None:
        """Mark the row as deleted, unless something of its workspace still shows the picture.

        The clean-up asks again, everywhere, before it deletes anything.
        """
        self.session.flush()  # the new picture has taken its place
        in_an_ad = select(AdVersion.id).where(
            AdVersion.workspace_id == file.workspace_id, cast(AdVersion.scene, String).like(f"%{file.storage_key}%")
        )
        unused = update(File).where(File.id == file.id, _unlinked(), ~in_an_ad.exists())
        self.session.execute(unused.values(deleted_at=now).execution_options(synchronize_session=False))

    def expired(self, before: datetime) -> list[int]:
        """The rows marked as deleted before this moment that no brand, product, person or ad uses."""
        rows = self.session.execute(select(File.id, File.storage_key).where(_expired(before)).order_by(File.id))
        return [file_id for file_id, key in rows.all() if not self._shown_by_an_ad(key)]

    def delete_expired(self, before: datetime) -> list[int]:
        """Delete those rows and return their ids; one that came into use meanwhile stays."""
        found = self.expired(before)
        gone = self.session.scalars(delete(File).where(File.id.in_(found), _expired(before)).returning(File.id))
        return list(gone)

    def named(self, keys: Collection[str], gone: Collection[int] = ()) -> set[str]:
        """Those of the keys that a row or an ad still names, not counting the rows in gone."""
        rows = select(File.storage_key).where(File.storage_key.in_(keys), File.id.not_in(gone))
        named = set(self.session.scalars(rows))
        return named | {key for key in keys if key not in named and self._shown_by_an_ad(key)}

    def _shown_by_an_ad(self, key: str) -> bool:
        return self.session.scalar(ads_naming(key).limit(1)) is not None


def _unlinked() -> ColumnElement[bool]:
    """No row links to the file."""
    return and_(
        ~select(ProductImage.file_id).where(ProductImage.file_id == File.id).exists(),
        ~select(ProductImage.cutout_file_id).where(ProductImage.cutout_file_id == File.id).exists(),
        ~select(AdRender.file_id).where(AdRender.file_id == File.id).exists(),
        ~select(AdVariant.id).where(AdVariant.picture_file_id == File.id).exists(),
        ~select(AdVariant.id).where(AdVariant.background_file_id == File.id).exists(),
        ~select(Brand.id).where(Brand.logo_file_id == File.id).exists(),
        ~select(User.id).where(User.avatar_file_id == File.id).exists(),
    )


def _expired(before: datetime) -> ColumnElement[bool]:
    return and_(File.deleted_at < before, _unlinked())
