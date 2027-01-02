"""What an AI may be asked about a finished ad, and its answer (P6-12, ADR 0065). It is an opinion, never a proof."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

WORST, BEST = 1, 5
LOW = 2
"""Up to this score the seller gets advice."""

NOTE_LENGTH = 200


class Criterion(StrEnum):
    """What is judged, in the order the seller reads it."""

    TONE_FIT = "tone_fit"
    FOCAL_POINT = "focal_point"
    CLUTTER = "clutter"
    AUDIENCE_FIT = "audience_fit"


@dataclass(frozen=True)
class Judgement:
    """One score from 1 to 5, and why, in both languages of the app. A note may be empty."""

    score: int
    note_en: str = ""
    note_bn: str = ""


Opinion = Mapping[Criterion, Judgement]
"""The judgement on each thing that was asked."""
