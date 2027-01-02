"""Validation and storage of uploaded product photos and logos.

The original bytes are never modified: the file is checked, fingerprinted with
SHA-256 and saved exactly as uploaded. The ad renderer later places this photo
as-is, and the integrity check compares against this fingerprint.
"""

import hashlib
import io
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

from app.domain.records import BlobStore
from app.domain.sentences import Said, say

# "MPO" is what many phone cameras write for ordinary JPEG photos.
ALLOWED_FORMATS = {"JPEG": ".jpg", "MPO": ".jpg", "PNG": ".png", "WEBP": ".webp"}

MAX_BYTES = 12 * 1024 * 1024  # a full-quality phone photo fits; Neon free holds 1 GB, so not more
# Decoding is rejected above this many pixels to protect small free-tier servers.
MAX_PIXELS = 25_000_000  # a 5040x3360 phone photo is 16.9 MP; 25 MP is still safe to decode in memory
MIN_SIDE_PRODUCT = 600  # below it a photo is accepted with a warning
MIN_SIDE_PRODUCT_HARD = 320  # below it no ad can look right, so the photo is refused
MIN_SIDE_LOGO = 64
EXTREME_ASPECT = 3.0

_EXIF_ORIENTATION = 0x0112
_QUARTER_TURNS = frozenset({5, 6, 7, 8})  # EXIF orientations that display the stored image turned by 90 degrees


class ImageRejected(ValueError):
    """The upload cannot be accepted. ``code`` is stable for clients and tests."""

    def __init__(self, code: str, message: Said) -> None:
        """Keep a stable code for programs and a message for people."""
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ImageWarning:
    """Something about an accepted image that the person may want to fix (for example a small size)."""

    code: str
    message: Said


@dataclass(frozen=True)
class ImageInfo:
    """What was learned about an accepted image: format, size, content type, hash and warnings."""

    width: int
    height: int
    format: str
    extension: str
    mode: str
    size_bytes: int
    sha256: str
    warnings: tuple[ImageWarning, ...]


def _open(data: bytes) -> Image.Image:
    """Open the bytes as an image without decoding the pixels yet; raises ImageRejected if they are not one."""
    try:
        return Image.open(io.BytesIO(data))
    except Image.DecompressionBombError:
        raise ImageRejected("too_many_pixels", say("image.too_many_pixels")) from None
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        raise ImageRejected("not_an_image", say("image.not_readable")) from None


def _validate(image: Image.Image, reject_below: int) -> None:
    """Refuse an unsupported format, too many pixels, a damaged file or an image below reject_below."""
    fmt = image.format or ""
    if fmt not in ALLOWED_FORMATS:
        reason = say("image.unsupported", format=fmt) if fmt else say("image.unsupported_unnamed")
        raise ImageRejected("unsupported_format", reason)
    width, height = image.size
    if width * height > MAX_PIXELS:
        raise ImageRejected(
            "too_many_pixels",
            say("image.too_many_pixels_of", width=width, height=height, most=MAX_PIXELS // 1000000),
        )
    try:
        image.load()  # decode fully so truncated or corrupt files are caught now
    except (OSError, SyntaxError, ValueError):
        raise ImageRejected("corrupt", say("image.damaged")) from None
    if min(width, height) < reject_below:
        raise ImageRejected("too_small", say("image.too_small", width=width, height=height, least=reject_below))


def _size_warnings(width: int, height: int, min_side: int) -> list[ImageWarning]:
    """Warnings about the image's dimensions: low resolution and extreme aspect ratio."""
    warnings: list[ImageWarning] = []
    if min(width, height) < min_side:
        warnings.append(
            ImageWarning(
                "low_resolution",
                say("image.low_resolution", width=width, height=height, least=min_side),
            )
        )
    if max(width, height) / min(width, height) > EXTREME_ASPECT:
        warnings.append(
            ImageWarning(
                "extreme_aspect",
                say("image.extreme_shape"),
            )
        )
    return warnings


def _orientation(image: Image.Image) -> int:
    """The EXIF orientation flag (1 = upright); damaged metadata counts as upright."""
    try:
        orientation = image.getexif().get(_EXIF_ORIENTATION, 1)
    except Exception:  # damaged metadata must not reject an otherwise good photo
        return 1
    return orientation if isinstance(orientation, int) else 1


def _displayed_size(image: Image.Image) -> tuple[int, int]:
    """Width and height as the photo is shown: orientations 5-8 turn it by 90 degrees (REG-022)."""
    width, height = image.size
    return (height, width) if _orientation(image) in _QUARTER_TURNS else (width, height)


def _content_warnings(image: Image.Image) -> list[ImageWarning]:
    """Warnings about the image's pixels and metadata: transparency, CMYK, animation and a rotation flag."""
    warnings: list[ImageWarning] = []
    mode = image.mode
    if mode in ("RGBA", "LA") or (mode == "P" and "transparency" in image.info):
        warnings.append(
            ImageWarning(
                "transparency",
                say("image.transparent"),
            )
        )
    if mode == "CMYK":
        warnings.append(ImageWarning("cmyk", say("image.cmyk")))
    if getattr(image, "n_frames", 1) > 1:
        warnings.append(ImageWarning("animated", say("image.animated")))
    if _orientation(image) != 1:
        warnings.append(
            ImageWarning(
                "exif_rotated",
                say("image.turned"),
            )
        )
    return warnings


def inspect_image(
    data: bytes, *, min_side: int = MIN_SIDE_PRODUCT, max_bytes: int = MAX_BYTES, reject_below: int = 0
) -> ImageInfo:
    """Validate an upload. Raises ImageRejected, or returns info with any warnings.

    Below ``min_side`` an image only gets a low-resolution warning; below ``reject_below`` it is refused.
    """
    if not data:
        raise ImageRejected("empty", say("image.empty"))
    if len(data) > max_bytes:
        raise ImageRejected("too_large", say("image.too_large", most=max_bytes // (1024 * 1024)))
    sha256 = hashlib.sha256(data).hexdigest()

    with _open(data) as image:
        _validate(image, reject_below)
        fmt = image.format or ""
        width, height = _displayed_size(image)
        return ImageInfo(
            width=width,
            height=height,
            format=fmt,
            extension=ALLOWED_FORMATS[fmt],
            mode=image.mode,
            size_bytes=len(data),
            sha256=sha256,
            warnings=(*_size_warnings(width, height, min_side), *_content_warnings(image)),
        )


CONTENT_TYPES = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def save_image(data: bytes, info: ImageInfo, storage: BlobStore, subdir: str) -> str:
    """Store the untouched bytes under the key ``subdir/<sha256><ext>`` and return that key.

    The name comes from the content hash, never from the user's file name, so there is no
    path-traversal risk and identical uploads share one file. The key is what the database stores.
    ``storage`` is any object from ``app.storage`` (local disk or a bucket).
    """
    key = f"{subdir}/{info.sha256}{info.extension}"
    if not storage.exists(key):
        storage.put(key, data, CONTENT_TYPES[info.extension])
    return key
