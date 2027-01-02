"""Upload inspection: the UT-IMG cases from docs/testing/unit.md."""

import hashlib
import io
import zipfile

import pytest
from PIL import Image

from app.domain.images import (
    MAX_BYTES,
    MIN_SIDE_LOGO,
    MIN_SIDE_PRODUCT,
    MIN_SIDE_PRODUCT_HARD,
    ImageRejected,
    inspect_image,
    save_image,
)
from app.storage.local import LocalStorage


def encode(image: Image.Image, fmt: str = "PNG", **options: object) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, fmt, **options)
    return buffer.getvalue()


def rejection(data: bytes, **options: int) -> str:
    with pytest.raises(ImageRejected) as caught:
        inspect_image(data, **options)
    return caught.value.code


def zip_bytes() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("a.txt", "not a picture")
    return buffer.getvalue()


@pytest.mark.tc("UT-IMG-001")
def test_an_empty_upload_is_rejected():
    assert rejection(b"") == "empty"


@pytest.mark.tc("UT-IMG-002")
def test_one_byte_over_the_limit_is_too_large():
    assert MAX_BYTES == 12 * 1024 * 1024
    assert rejection(b"\xff" * (MAX_BYTES + 1)) == "too_large"


@pytest.mark.tc("UT-IMG-003")
@pytest.mark.parametrize("data", [b"%PDF-1.4\n1 0 obj", b"just some text", zip_bytes()], ids=["pdf", "text", "zip"])
def test_a_file_that_is_not_an_image_is_rejected(data):
    assert rejection(data) == "not_an_image"


@pytest.mark.tc("UT-IMG-004")
@pytest.mark.parametrize("fmt", ["GIF", "BMP", "TIFF"])
def test_disallowed_formats_are_rejected(fmt):
    assert rejection(encode(Image.new("RGB", (800, 800)), fmt)) == "unsupported_format"


@pytest.mark.tc("UT-IMG-004")
@pytest.mark.parametrize(("fmt", "extension"), [("JPEG", ".jpg"), ("PNG", ".png"), ("WEBP", ".webp")])
def test_allowed_formats_are_accepted(fmt, extension):
    assert inspect_image(encode(Image.new("RGB", (800, 800)), fmt)).extension == extension


@pytest.mark.tc("UT-IMG-005")
def test_a_header_claiming_30000_by_30000_is_rejected_before_decoding(monkeypatch):
    image = Image.new("1", (30_000, 30_000))
    data = encode(image)
    monkeypatch.setattr(Image.Image, "load", lambda self: pytest.fail("decoded the pixels"))

    assert rejection(data) == "too_many_pixels"


@pytest.mark.tc("UT-IMG-006")
@pytest.mark.parametrize("size", [(319, 800), (800, 319)])
def test_a_product_photo_below_320_pixels_is_rejected(size):
    assert MIN_SIDE_PRODUCT_HARD == 320
    assert rejection(encode(Image.new("RGB", size)), reject_below=MIN_SIDE_PRODUCT_HARD) == "too_small"


@pytest.mark.tc("UT-IMG-006")
@pytest.mark.parametrize(("short_side", "warned"), [(320, True), (599, True), (600, False)])
def test_a_product_photo_below_600_pixels_is_accepted_with_a_warning(short_side, warned):
    assert MIN_SIDE_PRODUCT == 600
    info = inspect_image(encode(Image.new("RGB", (short_side, 800))), reject_below=MIN_SIDE_PRODUCT_HARD)

    assert ("low_resolution" in {warning.code for warning in info.warnings}) is warned


@pytest.mark.tc("UT-IMG-006")
def test_a_logo_below_64_pixels_is_rejected():
    assert MIN_SIDE_LOGO == 64
    assert rejection(encode(Image.new("RGB", (63, 63))), min_side=MIN_SIDE_LOGO, reject_below=MIN_SIDE_LOGO) == (
        "too_small"
    )


@pytest.mark.tc("UT-IMG-007")
def test_an_extreme_aspect_is_a_warning_not_a_rejection():
    info = inspect_image(encode(Image.new("RGB", (3000, 900))))

    assert "extreme_aspect" in {warning.code for warning in info.warnings}


@pytest.mark.tc("UT-IMG-008")
def test_the_same_bytes_give_the_same_hash_and_are_saved_unchanged(tmp_path):
    data = encode(Image.new("RGB", (800, 800), (40, 90, 160)), "JPEG")

    first, second = inspect_image(data), inspect_image(data)
    key = save_image(data, first, LocalStorage(tmp_path), "products")

    assert first.sha256 == second.sha256 == hashlib.sha256(data).hexdigest()
    assert (tmp_path / key).read_bytes() == data


@pytest.mark.tc("UT-IMG-009", "REG-022")
def test_a_rotated_jpeg_reports_its_displayed_size():
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 degrees clockwise to display
    info = inspect_image(encode(Image.new("RGB", (800, 600)), "JPEG", exif=exif))

    assert (info.width, info.height) == (600, 800)
    assert "exif_rotated" in {warning.code for warning in info.warnings}
