"""Pictures and sheets for people who rate the ads of the evaluation without knowing how they were made (P6-10).

Writes into one folder: `pictures/` with numbered files, `rater-01.csv` and so on, one for each person and each in an
order of its own, and `key.csv`, which says what is behind each number and is not given to the raters.
"""

from __future__ import annotations

import csv
import hashlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from evaluation_set import Case

from app.rendering.drawing import render_scene
from app.storage.local import LocalStorage

QUESTIONS = (
    "Eye goes to the right thing first (1-5) / চোখ প্রথমে ঠিক জিনিসে যায় (১-৫)",
    "Tidy, easy to read (1-5) / গোছানো, পড়তে সহজ (১-৫)",
    "Right tone for this request (1-5) / এই অনুরোধের সঙ্গে ভাষা ও ভাব মানানসই (১-৫)",
    "Right for these buyers (1-5) / এই ক্রেতাদের জন্য মানানসই (১-৫)",
    "Would you post it? (yes/no) / আপনি কি এটি পোস্ট করতেন? (হ্যাঁ/না)",
    "Notes / মন্তব্য",
)
"""The first four are the questions of the AI's opinion (P6-12), so that the two can be compared. 5 is best."""


@dataclass(frozen=True)
class RatedAd:
    """An ad to rate, and what the raters are not told.

    Attributes:
        case: Its brief.
        variant: Which of the plan's ads, from 0.
        scene: The ad.
        planned_by: The service that planned it, or `basic`.
        stops: Whether a check stops its approval.
    """

    case: Case
    variant: int
    scene: dict[str, Any]
    planned_by: str
    stops: bool


def write_rating(folder: Path, ads: Sequence[RatedAd], store: LocalStorage, raters: int) -> None:
    """Draw the ads and write the sheets. The same ads get the same numbers and orders every time."""
    pictures = folder / "pictures"
    pictures.mkdir(parents=True, exist_ok=True)
    for pattern in ("pictures/ad-*.png", "rater-*.csv"):  # of an earlier run, which may have had more
        for old in folder.glob(pattern):
            old.unlink()
    by_brief = {ad.case.id: ad for ad in ads}
    numbered = {f"ad-{number:02}.png": by_brief[name] for number, name in enumerate(_mixed(by_brief, "pictures"), 1)}
    for name, ad in numbered.items():
        (pictures / name).write_bytes(render_scene(ad.scene, store))
    for rater in range(1, raters + 1):
        own = _mixed(numbered, f"rater {rater}")
        rows = [[name, numbered[name].case.words, *[""] * len(QUESTIONS)] for name in own]
        _write(
            folder / f"rater-{rater:02}.csv", ["Picture / ছবি", "The seller asked / বিক্রেতা চেয়েছেন", *QUESTIONS], rows
        )
    _write(
        folder / "key.csv",
        ["picture", "brief", "variant", "arrangement", "size", "language", "planned_by", "stops_approval"],
        [
            [
                name,
                ad.case.id,
                str(ad.variant + 1),
                ad.scene["design"]["archetype"],
                ad.scene["size"],
                ad.scene["language"],
                ad.planned_by,
                "yes" if ad.stops else "no",
            ]
            for name, ad in numbered.items()
        ],
    )


def _mixed(names: Iterable[str], salt: str) -> list[str]:
    """The names in an order that looks random and is the same in every run."""
    return sorted(names, key=lambda name: hashlib.sha256(f"{salt}: {name}".encode()).digest())


def _write(path: Path, header: Sequence[str], rows: Iterable[Sequence[str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as file:  # with the mark, Excel reads the Bangla right
        csv.writer(file).writerows([header, *rows])
