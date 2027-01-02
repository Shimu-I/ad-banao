"""The ad's words can be read back out of the finished picture (P6-05, ADR 0060).

The reading is done in the seller's browser. Here only its text is compared with the ad's words.
"""

from app.domain.read_back import LIKENESS, likeness, words_of
from app.verification.rules.base import CANNOT, ISSUE, VERIFIED, Finding, RuleContext

MODULE = "ocr"


class WordsReadBack:
    """Advice only: the reader makes mistakes of its own, and a browser can send anything."""

    code = "words_read_back"
    tier = 2

    def applies(self, ctx: RuleContext) -> bool:
        """Only when somebody read the picture."""
        return ctx.read is not None and ctx.picture is not None

    def check(self, ctx: RuleContext) -> list[Finding]:
        """One finding that names every piece whose words were not found."""
        read, pieces = ctx.read or {}, [one.piece for one in ctx.picture.texts] if ctx.picture else []
        if not any(read.get(piece, "").strip() for piece in pieces):
            message = "No words could be read back from the picture."
            advice = "Look at the picture yourself before you approve it."
            return [Finding(MODULE, CANNOT, None, message, advice, code="read_nothing")]
        alike = {piece: round(likeness(read.get(piece, ""), words_of(ctx.scene, piece)), 2) for piece in pieces}
        unlike = [piece for piece, share in alike.items() if share < LIKENESS]
        if not unlike:
            message = "The words could be read back from the finished picture."
            return [Finding(MODULE, VERIFIED, None, message, evidence=alike, code="read_ok")]
        return [
            Finding(
                MODULE,
                ISSUE,
                None,
                f"Not read back as they were written: {', '.join(unlike)}.",
                "Look at these words in the picture. Ignore this if they are easy to read; otherwise choose a calmer "
                "background, another colour or bigger letters.",
                evidence=alike,
                code="read_differs",
                values={"pieces": unlike},
            )
        ]
