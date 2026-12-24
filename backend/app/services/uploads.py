"""Pictures in and out: the stored-picture result, rejected-image errors and the adult-content screen."""

from dataclasses import dataclass

from app.core.config import Settings
from app.core.errors import AppError, PayloadTooLargeError, ValidationFailedError
from app.domain.images import ImageRejected
from app.providers import vision

NOT_CHECKED_MESSAGE = (
    "The photo could not be checked for inappropriate content right now. It was saved; please make sure it is suitable."
)


@dataclass(frozen=True)
class Picture:
    """Stored picture bytes with what the response needs to serve them."""

    data: bytes
    media_type: str
    etag: str = ""
    filename: str = ""


def image_error(exc: ImageRejected) -> AppError:
    """Turn a rejected image into an error to raise: too large (413) or not acceptable (422)."""
    error = PayloadTooLargeError if exc.code == "too_large" else ValidationFailedError
    return error(exc.message, code=exc.code)


def screen_photo(settings: Settings, data: bytes) -> str:
    """Refuse adult or disturbing pictures. Calls the vision provider, so never inside a transaction.

    Returns:
        "ok", "off" (no Gemini key) or "failed" (could not check).

    Raises:
        ValidationFailedError: The picture looks adult or disturbing (code "inappropriate_image").
    """
    verdict = vision.judge_photo(settings, data)
    if verdict == vision.BLOCKED:
        raise ValidationFailedError(
            "This photo was not accepted because it looks adult or disturbing. Please choose a different photo.",
            code="inappropriate_image",
        )
    return verdict
