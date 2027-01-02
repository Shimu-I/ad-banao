"""ProfileService: the signed-in person's own account details and profile photo."""

from collections.abc import Callable

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.db.models import User
from app.domain import events
from app.domain.catalog import FileKind
from app.domain.events import DomainEvent
from app.domain.images import MIN_SIDE_LOGO, ImageRejected, inspect_image
from app.domain.sentences import say
from app.repositories import UserRepository
from app.schemas.auth import UserRead, UserUpdate
from app.services.accounts import read_account
from app.services.files import StorageService, StoredImage, register, replaced
from app.services.uow import UnitOfWork
from app.services.uploads import Picture, image_error, stored_picture
from app.storage import Storage

AVATAR_MAX_BYTES = 3 * 1024 * 1024  # the page sends a small cropped square, so this is generous

_REQUIRED = ("display_name", "language")
"""Fields that cannot be cleared: sending null leaves them as they are."""


class ProfileService:
    """The profile use cases for one request.

    Args:
        units: Opens a unit of work (one transaction, events published after commit).
        storage: Where profile photos are kept.
        settings: The app's settings.
    """

    def __init__(self, units: Callable[[], UnitOfWork], storage: Storage, settings: Settings) -> None:
        """Keep the request's resources."""
        self._units = units
        self._storage = storage
        self._settings = settings

    def read(self, user_id: int) -> UserRead:
        """The account's details."""
        with self._units() as uow:
            return read_account(self._settings, _account(uow, user_id))

    def update(self, user_id: int, command: UserUpdate) -> UserRead:
        """Change the name, business, phone or language; only the fields that were sent."""
        with self._units() as uow:
            user = _account(uow, user_id)
            changed = []
            for field, value in command.model_dump(exclude_unset=True).items():
                if (value is None and field in _REQUIRED) or getattr(user, field) == value:
                    continue
                setattr(user, field, value)
                changed.append(field)
            if changed:
                uow.record(DomainEvent(events.PROFILE_UPDATED, user.id, ", ".join(changed)))
            uow.commit()
            return read_account(self._settings, user)

    def photo(self, user_id: int) -> Picture:
        """The profile photo as stored."""
        with self._units() as uow:
            key = _account(uow, user_id).avatar_path
        return stored_picture(self._storage, key, say("account.no_photo"))

    def upload_photo(self, user_id: int, data: bytes) -> UserRead:
        """Check a new profile photo, store it, then put it on the account."""
        try:
            info = inspect_image(data, min_side=MIN_SIDE_LOGO, max_bytes=AVATAR_MAX_BYTES)
        except ImageRejected as exc:
            raise image_error(exc) from exc
        return self._set_photo(user_id, StorageService(self._storage).save(data, info, FileKind.AVATAR), "photo")

    def remove_photo(self, user_id: int) -> UserRead:
        """Take the photo off the account; the clean-up deletes the file later."""
        return self._set_photo(user_id, None, "photo removed")

    def _set_photo(self, user_id: int, image: StoredImage | None, detail: str) -> UserRead:
        with self._units() as uow:
            user = _account(uow, user_id)
            if image is not None or user.has_avatar:
                old, user.avatar_file = user.avatar_file, register(uow, None, user_id, image) if image else None
                replaced(uow, old, user.avatar_file)
                uow.record(DomainEvent(events.PROFILE_UPDATED, user.id, detail))
                uow.commit()
            return read_account(self._settings, user)


def _account(uow: UnitOfWork, user_id: int) -> User:
    user = UserRepository(uow.session).get(user_id)
    if user is None:
        raise NotFoundError(say("missing.user"))
    return user
