"""Pictures in and out: the stored-picture result, rejected-image errors and the adult-content screen."""

from dataclasses import dataclass

from app.ai.router import AiRouter
from app.core.config import Settings
from app.core.errors import AppError, NotFoundError, PayloadTooLargeError, ValidationFailedError
from app.domain.images import CONTENT_TYPES, ImageRejected
from app.providers import vision
from app.storage import Storage

NOT_CHECKED_MESSAGE = (
    "The photo could not be checked for inappropriate content right now. It was saved; please make sure it is suitable."
)
PICTURE_MISSING = "The picture of this ad is missing"


@dataclass(frozen=True)
class Picture:
    """A stored picture with what the response needs: its bytes, or a short-lived link to them (data is then empty)."""

    data: bytes
    media_type: str
    etag: str = ""
    filename: str = ""
    link: str | None = None


def stored_picture(storage: Storage, key: str | None, missing: str, etag: str = "", *, direct: bool = False) -> Picture:
    """A stored picture for showing; storage may be remote, so never call it inside a transaction.

    With a bucket the answer is a link, made without asking the bucket: a key with no file behind it then fails when
    the browser follows the link. With direct the app always serves the bytes, for a page that reads the pixels: its
    policy lets it show pictures from the bucket, not fetch them.

    Raises:
        NotFoundError: There is no key, or the app serves the file and it is not there; the message is `missing`.
    """
    if not key:
        raise NotFoundError(missing)
    media_type = CONTENT_TYPES.get("." + key.rsplit(".", 1)[-1], "application/octet-stream")
    link = None if direct else storage.link(key)
    data = b"" if link else storage.get(key)
    if data is None:
        raise NotFoundError(missing)
    return Picture(data, media_type, etag=etag, link=link)


def image_error(exc: ImageRejected) -> AppError:
    """Turn a rejected image into an error to raise: too large (413) or not acceptable (422)."""
    error = PayloadTooLargeError if exc.code == "too_large" else ValidationFailedError
    return error(exc.message, code=exc.code)


def screen_photo(checkers: AiRouter | Settings, data: bytes) -> str:
    """Refuse adult or disturbing pictures. Calls the vision provider, so never inside a transaction.

    Returns:
        "ok", "off" (no service has a key) or "failed" (could not check).

    Raises:
        ValidationFailedError: The picture looks adult or disturbing (code "inappropriate_image").
    """
    verdict = vision.judge_photo(checkers, data)
    if verdict == vision.BLOCKED:
        raise ValidationFailedError(
            "This photo was not accepted because it looks adult or disturbing. Please choose a different photo.",
            code="inappropriate_image",
        )
    return verdict
