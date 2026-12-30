"""The most common passwords, shipped in app/data so that the check needs no network (P3-18)."""

from functools import lru_cache
from pathlib import Path

_LIST = Path(__file__).resolve().parents[1] / "data" / "common_passwords.txt"


@lru_cache(maxsize=1)
def common_passwords() -> frozenset[str]:
    """The listed passwords in lower case, read once per process."""
    return frozenset(line.lower() for line in _LIST.read_text(encoding="utf-8").splitlines() if line)
