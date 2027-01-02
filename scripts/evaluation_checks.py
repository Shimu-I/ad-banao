"""Checks and repairs the ads of the evaluation, as they were made and with known errors put in (P6-10).

The rules, the order of the repairs and what stops an approval are the app's own. An error is put in the way it happens
in the app: the product or brand changes after the ad was made, the seller types a wrong text or picks a colour that
cannot be read, a file is exchanged. Each kind is put into one of the three ads of every brief it fits.
"""

from __future__ import annotations

import io
import json
import os
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from evaluation_set import PHOTO_KEY, Brand, Case, Product
from PIL import Image, ImageOps

from app.domain.catalog import Language
from app.domain.check_rules import RULES
from app.domain.grounding import facts_from_product, offer_facts
from app.domain.readability import MeasuredAd
from app.rendering.drawing import measure_scene, render_scene
from app.storage.local import LocalStorage
from app.verification.ads import overall
from app.verification.repair import Judge, repair
from app.verification.rules import VERIFIED, Finding, RuleContext
from app.verification.rules.base import NewWords

Writer = Callable[[Product, Brand], NewWords]
OTHER_PHOTO_KEY = "products/other.jpg"
WORKERS = min(4, os.cpu_count() or 1)  # the renderer leaves Python's lock while it works on pixels


@dataclass(frozen=True)
class MadeAd:
    """One ad and the facts it is checked against.

    Attributes:
        case: The brief it was made for.
        variant: Which of the plan's ads, from 0.
        scene: The saved ad.
        product: The product now; None when it is still the one of the brief.
        brand: The shop now, in the same way.
        offer_ends_on: The last day of the offer.
        picture: The finished picture in storage; None when it is the one this scene draws.
    """

    case: Case
    variant: int
    scene: dict[str, Any]
    product: Product | None = None
    brand: Brand | None = None
    offer_ends_on: date | None = None
    picture: bytes | None = None

    def with_scene(self, **changes: object) -> MadeAd:
        """The ad with these fields of its scene changed."""
        return replace(self, scene={**self.scene, **changes})

    def says(self, english: str, bangla: str) -> str:
        """The text in the language of the ad."""
        return bangla if self.scene["language"] == Language.BN else english


@dataclass(frozen=True)
class PutIn:
    """A kind of error.

    Attributes:
        name: What went wrong, for the report.
        rule: The rule that has to find it.
        put: Makes the ad with the error, or None when the error does not fit this ad.
        has_repair: Whether the app can repair it; the others need the seller.
    """

    name: str
    rule: str
    put: Callable[[MadeAd, LocalStorage, date], MadeAd | None]
    has_repair: bool = True


@dataclass(frozen=True)
class AdCheck:
    """What the checks and the repair made of one ad.

    Attributes:
        variant: Which of the plan's ads, from 0.
        error: The error that was put in; empty for the ad as it was made.
        found: Whether the rule for that error reported it; None without an error.
        stops: What stops the approval, as `rule: code`.
        repaired: Those of `stops` that the repair took away.
        advice: The advice, as `rule: code`.
        advice_followed: Those of `advice` that the repair took away.
        approvable: Whether the ad can be approved as it is.
        approvable_after: Whether it can after the repair.
    """

    variant: int
    error: str
    found: bool | None
    stops: list[str]
    repaired: list[str]
    advice: list[str]
    advice_followed: list[str]
    approvable: bool
    approvable_after: bool


# --- the errors ---------------------------------------------------------------------------------------------------


def _lower_price(ad: MadeAd, _store: LocalStorage, _today: date) -> MadeAd:
    product = ad.case.product
    return replace(ad, product=replace(product, price=(product.price * Decimal("0.9")).quantize(Decimal(1))))


def _renamed_brand(ad: MadeAd, _store: LocalStorage, _today: date) -> MadeAd:
    return replace(ad, brand=replace(ad.case.brand, name=f"{ad.case.brand.name} BD"))


def _claim(ad: MadeAd, _store: LocalStorage, _today: date) -> MadeAd:
    return ad.with_scene(headline=ad.says("Guaranteed best quality", "সেরা মানের গ্যারান্টি"))


def _number(ad: MadeAd, _store: LocalStorage, _today: date) -> MadeAd:
    return ad.with_scene(tagline=ad.says("Loved by 5,381 buyers", "৫,৩৮১ জন ক্রেতার পছন্দ"))


def _phone(ad: MadeAd, _store: LocalStorage, _today: date) -> MadeAd:
    extra = {"text": ad.says("Call 01700000000", "কল করুন ০১৭০০০০০০০০"), "x": 5, "y": 5}
    return ad.with_scene(layout={"extras": [extra]})


def _pale_words(ad: MadeAd, _store: LocalStorage, _today: date) -> MadeAd:
    # With the patch on, the renderer itself puts a readable ground behind words of any colour.
    return ad.with_scene(layout={"panel": False, "headline": {"color": ad.scene["design"]["colors"]["background"]}})


def _wrong_discount(ad: MadeAd, _store: LocalStorage, _today: date) -> MadeAd | None:
    real = facts_from_product(ad.case.product).discount_percent
    if real is None:
        return None
    said = f"{real + 12:f}"
    bangla = said.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
    return ad.with_scene(badge=ad.says(f"{said}% off", f"{bangla}% ছাড়"))


def _offer_over(ad: MadeAd, _store: LocalStorage, today: date) -> MadeAd:
    return replace(ad, offer_ends_on=today - timedelta(days=1))


def _new_photo(ad: MadeAd, _store: LocalStorage, _today: date) -> MadeAd:
    return replace(ad, product=replace(ad.case.product, image_path=OTHER_PHOTO_KEY))


def _other_picture(ad: MadeAd, store: LocalStorage, _today: date) -> MadeAd:
    return replace(ad, picture=render_scene({**ad.scene, "photo_key": OTHER_PHOTO_KEY}, store))


ERRORS = (
    PutIn("price lowered after the ad was made", "price_matches", _lower_price),
    PutIn("brand renamed after the ad was made", "brand_name_matches", _renamed_brand),
    PutIn("claim without a fact in the headline", "claims_supported", _claim),
    PutIn("invented number in the tagline", "claims_supported", _number),
    PutIn("unknown phone number in an added text", "claims_supported", _phone),
    PutIn("headline in the background's colour, patch switched off", "text_contrast", _pale_words),
    PutIn("wrong discount on the badge", "offer_maths", _wrong_discount),
    PutIn("offer is over", "offer_running", _offer_over, has_repair=False),
    PutIn("product has a new photo", "photo_unchanged", _new_photo),
    PutIn("finished picture shows another product", "product_pixels", _other_picture),
)
"""At least one error for each rule that stops an approval."""


# --- checking and repairing ---------------------------------------------------------------------------------------


def check_ads(ads: Sequence[MadeAd], store: LocalStorage, write: Writer, *, today: date) -> list[AdCheck]:
    """Check and repair the ads of one brief, first as they are, then each with its share of the errors.

    Args:
        ads: The ads of the plan. Their photo is in the store.
        store: Where the pictures are.
        write: New words from the product and the shop as they are now, for a repair that needs them. Called from
            several threads.
        today: The day of the check.
    """
    with Image.open(io.BytesIO(store.get(PHOTO_KEY) or b"")) as photo:
        other = io.BytesIO()
        ImageOps.invert(photo.convert("RGB")).save(other, "JPEG", quality=90)
    store.put(OTHER_PHOTO_KEY, other.getvalue())
    start = int(ads[0].case.id.rpartition("-")[2])

    checker = _Checker(store, write, today)

    def with_error(numbered: tuple[int, PutIn]) -> AdCheck | None:
        number, error = numbered
        ad = error.put(ads[(start + number) % len(ads)], store, today)
        return checker.check(ad, error) if ad else None

    with ThreadPoolExecutor(WORKERS) as pool:
        made = list(pool.map(checker.check, ads))
        broken = [one for one in pool.map(with_error, enumerate(ERRORS)) if one is not None]
    return [*made, *broken]


class _Checker:
    """Checks and repairs the ads of one brief; a scene that was measured is not drawn again."""

    def __init__(self, store: LocalStorage, write: Writer, today: date) -> None:
        self._store, self._write, self._today = store, write, today
        self._measured: dict[str, MeasuredAd] = {}

    def check(self, ad: MadeAd, error: PutIn | None = None) -> AdCheck:
        brief = ad.case.brief
        ends = ad.offer_ends_on or (date.fromisoformat(brief["offer_ends_on"]) if brief.get("offer_ends_on") else None)
        offer = offer_facts(brief.get("offer_text", ""), ends)
        product, brand = ad.product or ad.case.product, ad.brand or ad.case.brand

        def draw(scene: dict[str, Any], saved: bytes | None = None) -> RuleContext:
            return RuleContext(
                {**scene, "offer": offer},
                product,
                brand,
                photo_is_stored=True,
                picture=self._measure(scene, saved),
                offer_ends_on=ends,
                today=self._today,
            )

        def look(scene: dict[str, Any]) -> RuleContext:
            return draw(scene, ad.picture if scene == ad.scene else None)

        done = repair(ad.scene, Judge(look, RULES, draw=draw), write=lambda: self._write(product, brand))
        stops = [one for one in done.before if one.blocking and one.result != VERIFIED]
        advice = [one for one in done.before if not one.blocking and one.result != VERIFIED]
        return AdCheck(
            variant=ad.variant,
            error=error.name if error else "",
            found=any(one.rule == error.rule for one in stops) if error else None,
            stops=_named(stops),
            repaired=_named(one for one in stops if one.fixed_by),
            advice=_named(advice),
            advice_followed=_named(one for one in advice if one.fixed_by),
            approvable=overall(list(done.before)) == VERIFIED,
            approvable_after=overall(list(done.findings)) == VERIFIED,
        )

    def _measure(self, scene: dict[str, Any], picture: bytes | None) -> MeasuredAd:
        if picture is not None:
            return measure_scene(scene, self._store, picture)
        key = json.dumps(scene, sort_keys=True)
        if key not in self._measured:  # two threads may measure the same one; the result is the same
            self._measured[key] = measure_scene(scene, self._store)
        return self._measured[key]


def _named(findings: Iterable[Finding]) -> list[str]:
    return [f"{one.rule}: {one.code}" for one in findings]


# --- the numbers --------------------------------------------------------------------------------------------------


def missed_errors(checks: Iterable[AdCheck]) -> list[AdCheck]:
    """The ads whose error was not found."""
    return [one for one in checks if one.found is False]


def repair_rate(checks: Sequence[AdCheck]) -> float | None:
    """The share of the problems that stop an approval and that the repair took away; None without a problem."""
    problems = sum(len(one.stops) for one in checks)
    return sum(len(one.repaired) for one in checks) / problems if problems else None


def repairable(checks: Iterable[AdCheck]) -> list[AdCheck]:
    """Without the errors that the app has no repair for."""
    without = {error.name for error in ERRORS if not error.has_repair}
    return [one for one in checks if one.error not in without]


def summary_of_checks(checks: Sequence[AdCheck]) -> list[str]:
    """Two tables in Markdown: the ads as they were made, and the ads with errors."""
    made = [one for one in checks if not one.error]
    stopped = [one for one in made if not one.approvable]
    lines = [
        "| Ads as they were made | ads | share |",
        "|---|---|---|",
        f"| checked | {len(made)} | |",
        f"| cannot be approved (blocking rate) | {len(stopped)} | {_share(len(stopped), len(made))} |",
        f"| of those, can be approved after the repair | {sum(one.approvable_after for one in stopped)} | "
        f"{_share(sum(one.approvable_after for one in stopped), len(stopped))} |",
        f"| with advice | {sum(bool(one.advice) for one in made)} | "
        f"{_share(sum(bool(one.advice) for one in made), len(made))} |",
        "",
        "| Found on them | kind | times | repaired |",
        "|---|---|---|---|",
    ]
    for kind, found, gone in (
        ("stops the approval", [x for one in made for x in one.stops], [x for one in made for x in one.repaired]),
        ("advice", [x for one in made for x in one.advice], [x for one in made for x in one.advice_followed]),
    ):
        repaired = Counter(gone)
        lines += [f"| {name} | {kind} | {count} | {repaired[name]} |" for name, count in Counter(found).most_common()]
    lines += [
        "",
        "| Error put in | ads | found | problems | repaired | can be approved then |",
        "|---|---|---|---|---|---|",
    ]
    for error in ERRORS:
        group = [one for one in checks if one.error == error.name]
        name = error.name if error.has_repair else f"{error.name} (no repair)"
        lines.append(
            f"| {name} | {len(group)} | {sum(one.found is True for one in group)} | "
            f"{sum(len(one.stops) for one in group)} | {sum(len(one.repaired) for one in group)} | "
            f"{sum(one.approvable_after for one in group)} |"
        )
    return lines


def _share(part: int, whole: int) -> str:
    return f"{part / whole:.1%}" if whole else "-"
