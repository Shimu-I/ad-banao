"""StorageService: a picture's bytes go to the storage, its row goes to `files` with the change that uses it.

The bytes come first, with no transaction open (storage may be remote). If the change is not saved, they are left
without a row, and the clean-up job collects them (P3-06). The other way round, a row could point at nothing.
"""

import hashlib
from dataclasses import asdict, dataclass

from app.db.models import File
from app.domain.ads import store_png
from app.domain.catalog import FileKind
from app.domain.images import CONTENT_TYPES, ImageInfo, save_image
from app.repositories import FileRepository
from app.services.uow import UnitOfWork
from app.storage import Storage

FOLDERS = {
    FileKind.PRODUCT_PHOTO: "products",
    FileKind.LOGO: "brands",
    FileKind.AVATAR: "avatars",
    FileKind.AD_RENDER: "ads",
    FileKind.BACKGROUND: "backgrounds",
}
KIND_OF_FOLDER = {folder: kind for kind, folder in FOLDERS.items()}


@dataclass(frozen=True)
class StoredImage:
    """A picture whose bytes are in the storage, ready to be registered."""

    storage_key: str
    kind: str
    mime_type: str
    sha256: str
    byte_size: int
    width: int
    height: int


def stored_image(key: str, info: ImageInfo) -> StoredImage:
    """Describe a picture that was checked; its folder says what it is for."""
    return StoredImage(
        storage_key=key,
        kind=KIND_OF_FOLDER[key.partition("/")[0]],
        mime_type=CONTENT_TYPES[info.extension],
        sha256=info.sha256,
        byte_size=info.size_bytes,
        width=info.width,
        height=info.height,
    )


class StorageService:
    """Writes pictures to the storage. Call it with no transaction open."""

    def __init__(self, storage: Storage) -> None:
        """Keep the storage."""
        self._storage = storage

    def save(self, data: bytes, info: ImageInfo, kind: FileKind) -> StoredImage:
        """Store a checked picture unchanged, under a name made from its content."""
        return stored_image(save_image(data, info, self._storage, FOLDERS[kind]), info)

    def save_render(self, png: bytes, width: int, height: int) -> StoredImage:
        """Store a finished ad."""
        return StoredImage(
            storage_key=store_png(self._storage, png),
            kind=FileKind.AD_RENDER,
            mime_type="image/png",
            sha256=hashlib.sha256(png).hexdigest(),
            byte_size=len(png),
            width=width,
            height=height,
        )


def register(uow: UnitOfWork, workspace_id: int | None, user_id: int, image: StoredImage) -> File:
    """The row of a stored picture in this unit of work; no workspace means the person's own profile photo."""
    return FileRepository(uow.session).put(workspace_id, user_id, asdict(image))
