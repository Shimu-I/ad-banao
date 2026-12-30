"""Checks on the words a user sends before they can end up in an ad."""

from app.core.errors import ValidationFailedError
from app.domain.moderation import bad_words_message, find_bad_words


def reject_bad_words(where: str, *texts: object) -> None:
    """Refuse rude or inappropriate words in anything that can end up in an ad.

    Args:
        where: What the texts are, for the message (for example "ad text").
        *texts: Strings, or lists, sets and dictionaries of them; empty values are skipped.

    Raises:
        ValidationFailedError: A text holds a listed word (code "inappropriate_text").
    """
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
        raise ValidationFailedError(bad_words_message(words, where), code="inappropriate_text")
