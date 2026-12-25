"""Public ids: what the outside world may see instead of a row number."""

import secrets
import time
import uuid

_VERSION = 0x7 << 76
_VARIANT = 0b10 << 62


def uuid7() -> uuid.UUID:
    """Return a version 7 UUID (RFC 9562): the time in milliseconds, then 74 random bits.

    Ids made later sort later, so a unique index grows at its end; ids of the same millisecond have no order. Python
    has its own `uuid.uuid7` only from 3.14.
    """
    milliseconds = time.time_ns() // 1_000_000
    return uuid.UUID(int=milliseconds << 80 | _VERSION | secrets.randbits(12) << 64 | _VARIANT | secrets.randbits(62))
