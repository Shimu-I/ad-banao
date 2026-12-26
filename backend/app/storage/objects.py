"""What a storage backend tells about an object without reading it."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class StoredObject:
    """One stored object: its key, when its bytes were last written (UTC), and their size."""

    key: str
    stored_at: datetime
    size_bytes: int
