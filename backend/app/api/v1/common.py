"""Helpers shared by the brand and product routers."""

from fastapi import HTTPException, UploadFile

from app.core.config import get_settings
from app.domain.images import MAX_BYTES, ImageRejected
from app.domain.moderation import bad_words_message, find_bad_words
from app.providers import vision


def read_upload(file: UploadFile) -> bytes:
    """Read an upload without loading more than the size limit (plus one byte to detect overflow)."""
    return file.file.read(MAX_BYTES + 1)


def image_error(exc: ImageRejected) -> HTTPException:
    """Turn a rejected image into an HTTP error: 413 when too large, 422 otherwise."""
    status = 413 if exc.code == "too_large" else 422
    return HTTPException(status_code=status, detail={"code": exc.code, "message": exc.message})


def reject_bad_words(where: str, *texts: object) -> None:
    """Refuse rude or inappropriate words in anything that can end up in an ad."""
    flat: list[str] = []
    for item in texts:
        if isinstance(item, (list, tuple, set)):
            flat.extend(str(x) for x in item)
        elif isinstance(item, dict):
            flat.extend(str(x) for x in item.values())
        elif item:
            flat.append(str(item))
    words = find_bad_words(*flat)
    if words:
        raise HTTPException(
            status_code=422, detail={"code": "inappropriate_text", "message": bad_words_message(words, where)}
        )


def screen_photo(data: bytes) -> str:
    """Refuse adult or disturbing pictures. Returns "ok", "off" (no Gemini key) or "failed" (could not check)."""
    verdict = vision.judge_photo(get_settings(), data)
    if verdict == vision.BLOCKED:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "inappropriate_image",
                "message": (
                    "This photo was not accepted because it looks adult or disturbing. Please choose a different photo."
                ),
            },
        )
    return verdict


NOT_CHECKED_MESSAGE = (
    "The photo could not be checked for inappropriate content right now. It was saved; please make sure it is suitable."
)
