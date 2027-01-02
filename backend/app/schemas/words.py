"""The code and values of a sentence, in every answer that holds one (ADR 0063)."""

from typing import Any, Self

from pydantic import BaseModel

from app.domain.sentences import words_of


class MessageWords(BaseModel):
    """Names a sentence, so that a page can say it in its own language; a code it does not know shows the sentence."""

    code: str  # listed in tests/contract/messages.json
    values: dict[str, Any]  # what the sentence mentions; a value can be the words of another sentence

    @classmethod
    def of(cls, text: str) -> Self | None:
        """The words of a sentence made by `say`; None for any other text."""
        words = words_of(text)
        return cls.model_validate(words) if words else None
