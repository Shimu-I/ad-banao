"""Read the words of a drawn picture back with Tesseract (UT-RND-005, E2E-AD-006).

A computer without Tesseract's Bangla data skips such tests. CI installs it (scripts/install_tesseract.sh) and
never skips.
"""

import difflib
import io
import os
import re
import shutil
import subprocess
import unicodedata

import pytest
from PIL import Image

READABLE = 0.9
"""One long and short vowel sign mixed up in a long text is still read; broken conjuncts score far less."""


def likeness(picture: Image.Image, words: str) -> float:
    """How much of the words Tesseract reads in the picture: 1 is every letter, 0 is none."""
    out = io.BytesIO()
    picture.save(out, "PNG")
    command = ["tesseract", "stdin", "stdout", "-l", "ben", "--psm", "6"]
    read = subprocess.run(command, input=out.getvalue(), capture_output=True, check=True).stdout.decode()
    return difflib.SequenceMatcher(None, _letters(read), _letters(words)).ratio()


def _letters(text: str) -> str:
    return re.sub(r"[\s\u200b-\u200d]+", " ", unicodedata.normalize("NFC", text)).strip()


def _can_read_bangla() -> bool:
    if not shutil.which("tesseract"):
        return False
    listed = subprocess.run(["tesseract", "--list-langs"], capture_output=True, check=False).stdout.decode()
    return "ben" in listed.split()


needs_tesseract = pytest.mark.skipif(
    not _can_read_bangla() and not os.environ.get("CI"), reason="tesseract with its Bangla data is not installed here"
)
