"""Reads a version of the playbook, checks it completely, and keeps it.

A version that a stored design names never changes: a change is a new file, v<n+1>.json, and a higher PLAYBOOK_VERSION.
Run `python -m app.ai.playbook.loader` from backend/ to write schema.json again after a change of the models.
"""

import json
from functools import lru_cache
from pathlib import Path

from pydantic import ValidationError

from app.ai.playbook.model import Playbook

PLAYBOOK_VERSION = 1
"""The version new designs are made with. Kept with every design."""

_FOLDER = Path(__file__).parent


class PlaybookError(Exception):
    """The playbook file is missing or has a mistake; the message says which."""


def load_playbook(version: int = PLAYBOOK_VERSION) -> Playbook:
    """The checked playbook of a version. The file is read once.

    Raises:
        PlaybookError: There is no such version, or its file has a mistake.
    """
    return _load(version)


@lru_cache(maxsize=4)
def _load(version: int) -> Playbook:
    try:
        text = (_FOLDER / f"v{version}.json").read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise PlaybookError(f"there is no playbook version {version}") from exc
    return parse_playbook(text, version)


def parse_playbook(text: str, version: int) -> Playbook:
    """Check the text of a playbook file.

    Args:
        text: The JSON.
        version: The version the file is named after.

    Raises:
        PlaybookError: The text is no playbook, or not that version.
    """
    try:
        playbook = Playbook.model_validate_json(text)
    except ValidationError as exc:
        raise PlaybookError(f"playbook version {version}: {exc}") from exc
    if playbook.version != version:
        raise PlaybookError(f"the file of playbook version {version} says version {playbook.version}")
    return playbook


def schema_text() -> str:
    """The JSON Schema (draft 2020-12) of a playbook file, as in schema.json. Checks between entries are not in it."""
    return json.dumps(Playbook.model_json_schema(), indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    (_FOLDER / "schema.json").write_text(schema_text(), encoding="utf-8")
