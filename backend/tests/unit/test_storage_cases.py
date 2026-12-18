"""Storage keys: SEC-INJ-005 (the backend round trip, IT-STOR-001, is in test_storage.py)."""

import pytest

from app.storage.keys import check_key


@pytest.mark.tc("SEC-INJ-005")
@pytest.mark.parametrize(
    "key",
    ["../../etc/passwd", "/etc/passwd", "C:/Windows/win.ini", "products/a\x00.png"],
    ids=["traversal", "absolute", "drive", "nul"],
)
def test_unsafe_storage_keys_are_rejected(key):
    with pytest.raises(ValueError, match="unsafe storage key"):
        check_key(key)
