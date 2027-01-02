"""Finding a phrase in a text, in English and Bangla."""

import re
import unicodedata

BANGLA = re.compile(r"[\u0980-\u09e3]")
"""Letters and their signs; the taka sign and the digits say no language."""


def plain(text: str) -> str:
    """The text for comparing: one form for each letter, no capitals, single spaces."""
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def says(text: str, phrase: str) -> bool:
    """Whether the plain text has the phrase as whole words. Bangla words take endings, so only their start counts."""
    wanted = plain(phrase)
    end = "" if BANGLA.search(wanted) else r"(?!\w)"
    return re.search(rf"(?<![\w\u0980-\u09ff]){re.escape(wanted)}{end}", text) is not None


def has_phrase(text: str, phrase: str) -> bool:
    """Whether the text has the phrase as whole words, in any case; a Bangla one also with an ending."""
    return says(plain(text), phrase)
