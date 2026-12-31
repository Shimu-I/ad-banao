"""CutoutService: the photo of a product without its background (P5-16, ADR 0055).

The browser finds the product and sends its result. Only the outline is used: the picture that is kept is cut from the
stored original here, so the product looks exactly as in the seller's photo. The original stays as it is.
"""

from collections.abc import Callable
from contextlib import AbstractContextManager

from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.db.models import Product
from app.domain import events
from app.domain.catalog import FileKind
from app.domain.images import ImageRejected, inspect_image
from app.rendering.cutout import CutoutError, make_cutout
from app.schemas.profiles import ProductRead
from app.services.catalogue import commit_product, editable_product, owned_product
from app.services.files import StorageService, register, replaced
from app.services.uow import UnitOfWork
from app.services.uploads import Picture, image_error, stored_picture
from app.services.workspaces import scope
from app.storage import Storage

OTHER_PHOTO = "The product has another photo now. Remove the background again."
NO_PHOTO = "The product photo is missing. Add the photo again."


class CutoutService:
    """Keeps and shows cutouts for one request.

    Args:
        units: Opens a unit of work (one transaction, events published after commit).
        storage: Where photos and cutouts are kept.
        drawing_turn: Held while a photo is decoded, which takes as much memory as drawing an ad.
    """

    def __init__(
        self, units: Callable[[], UnitOfWork], storage: Storage, drawing_turn: AbstractContextManager[object]
    ) -> None:
        """Keep the request's resources."""
        self._units = units
        self._storage = storage
        self._drawing_turn = drawing_turn

    def add(self, user_id: int, product_id: int, outline: bytes, photo_sha256: str) -> ProductRead:
        """Cut the product out of its photo and keep the result next to it.

        Args:
            user_id: Who asks.
            product_id: The product.
            outline: A picture made from the photo; its clear parts are left out.
            photo_sha256: The fingerprint of the photo it was made from.

        Raises:
            ConflictError: The product is archived or has another photo now.
            NotFoundError: The workspace has no such product, or its photo is gone.
            ValidationFailedError: The outline is no picture, or cannot belong to the photo.
        """
        try:
            inspect_image(outline)
        except ImageRejected as exc:
            raise image_error(exc) from exc
        with self._units() as uow:
            key = _with_photo(uow, scope(uow, user_id), product_id, photo_sha256).image_path
        photo = self._storage.get(key) if key else None
        if photo is None:
            raise NotFoundError(NO_PHOTO)
        try:
            with self._drawing_turn:
                cut = make_cutout(photo, outline)
        except CutoutError as exc:
            raise ValidationFailedError(exc.message, code=exc.code) from exc
        stored = StorageService(self._storage).save(cut, inspect_image(cut), FileKind.CUTOUT)
        with self._units() as uow:
            product = _with_photo(uow, scope(uow, user_id), product_id, photo_sha256, lock=True)
            old, new = product.cutout, register(uow, product.workspace_id, user_id, stored)
            product.cutout = new
            replaced(uow, old, new)
            return commit_product(uow, product, user_id, events.PRODUCT_UPDATED)

    def picture(self, user_id: int, product_id: int) -> Picture:
        """The photo without its background."""
        with self._units() as uow:
            key = owned_product(uow, scope(uow, user_id), product_id).cutout_path
        return stored_picture(self._storage, key, "The background of this photo was not removed")


def _with_photo(
    uow: UnitOfWork, workspace_id: int, product_id: int, photo_sha256: str, *, lock: bool = False
) -> Product:
    """The product, while it can be changed and still has the photo with this fingerprint."""
    product = editable_product(uow, workspace_id, product_id, lock=lock)
    if product.image_sha256 != photo_sha256:
        raise ConflictError(OTHER_PHOTO)
    return product
