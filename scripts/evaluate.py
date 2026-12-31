#!/usr/bin/env python3
"""Run the 50 briefs of backend/tests/evaluation/briefs.jsonl through what the app has so far, and measure it (P5-09).

    python scripts/evaluate.py                     # make evaluate: stand-in AI, no network; checks that all of it runs
    python scripts/evaluate.py --real              # the AI services with a key in .env; uses their free daily quota
    python scripts/evaluate.py --real --limit 5    # only the first five briefs
    python scripts/evaluate.py --real --ask plan   # only this AI step (and the picture), to save quota

Each brief goes through five steps, all with the app's own code:

    rules     the plain rules read the seller's words
    draft     an AI reads the same words
    copy      an AI writes the ad's texts, which are checked against the facts (how the app makes ads until P5-15)
    plan      an AI plans three variants with their texts and choices, which are checked too
    render    the three variants of the plan are drawn, each in its arrangement, on a library picture or one drawn
              by code; without a plan, one ad with the copy

Writes reports/evaluation/summary.md (rates and times) and results.json (every brief). An AI step ends as `first` (the
first reply was valid), `repaired` (the second reply of the same service), `later` (more replies, or another service
after a bad reply), `basic` (no reply was valid, the app used its plain text or rules) or `no_reply` (no service
answered). Validity is counted over the briefs that got a reply. Exit code: 0, 1 when an ad could not be drawn, 2 when
--real finds no key.

Every brief starts with all services in good health, so two bad replies do not shut a service out for the rest of the
run. The daily budgets of the settings hold for the run, but a run does not see the calls the app made that day.
"""

from __future__ import annotations

import argparse
import io
import json
import logging
import math
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal
from functools import lru_cache, partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.ai.briefs import read_words
from app.ai.planner.inputs import Buyers, PlanInput
from app.ai.planner.plan import make_plan
from app.ai.planner.scene import variant_scene
from app.ai.planner.spec import DesignSpec
from app.ai.router import AiRouter, AiTask, CallsInMemory
from app.ai.schemas import CopyReply
from app.ai.setup import daily_budgets
from app.core.config import AiSettings, Settings
from app.domain.ads import SceneError, build_scene
from app.domain.briefs import BriefField, basic_draft
from app.domain.catalog import CopySource, Currency, Language, Template
from app.domain.generation import Provider, generate_copy
from app.domain.grounding import facts_from_product
from app.providers.llm import providers_from_settings
from app.rendering.backgrounds import LIBRARY
from app.rendering.drawing import render_scene
from app.rendering.render import can_read_photo
from app.rendering.scene import SIZES
from app.services.backgrounds import BackgroundService
from app.services.uow import UnitOfWork
from app.storage.local import LocalStorage

ROOT = Path(__file__).resolve().parents[1]
BRIEFS = ROOT / "backend" / "tests" / "evaluation" / "briefs.jsonl"
REPORTS = ROOT / "reports" / "evaluation"
VALID_TARGET = 0.95  # the exit gate of P5: valid at first or after one repair
SECONDS_TARGET = 20.0  # the exit gate of P5: 95 of 100 ads are made faster than this
PAUSE = 5.0  # seconds between briefs in a real run: the free plans also limit the calls per minute
PHOTO_KEY = "products/photo.jpg"
AI_STEPS = ("draft", "copy", "plan")
WRITERS = ("copy", "plan")  # the last one that ran decides what is drawn
OUTCOMES = ("first", "repaired", "later", "basic", "no_reply")
VALID = ("first", "repaired")
NO_KEY = 2
REFUSED = "Your last reply to the request below could not be used: "


# --- the briefs ---------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Product:
    """A product of the set, with the attributes that the app reads from a stored one."""

    name: str
    price: Decimal
    original_price: Decimal | None
    unit: str
    key_features: tuple[str, ...]
    allowed_claims: tuple[str, ...]
    id: int = 1
    description: str | None = None
    currency: str = Currency.BDT
    specs: Mapping[str, Any] = field(default_factory=dict)
    image_path: str = PHOTO_KEY
    is_archived: bool = False


@dataclass(frozen=True)
class Brand:
    """The shop of a product of the set."""

    name: str
    logo_path: str | None = None
    primary_colors: tuple[str, ...] = ()
    is_archived: bool = False


@dataclass(frozen=True)
class Case:
    """One brief of the set.

    Attributes:
        id: Its name in the results.
        words: How the seller asks for the ad.
        said: What the words say, by the names of the brief's form; prices as text.
        brief: The filled-in form, without the product.
        product: What is sold.
        brand: The shop.
    """

    id: str
    words: str
    said: dict[str, str]
    brief: dict[str, str]
    product: Product
    brand: Brand


def load_cases(path: Path = BRIEFS) -> list[Case]:
    """The briefs of the set, in the order of the file."""
    return [_case(json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _case(row: dict[str, Any]) -> Case:
    facts = row["product"]
    product = Product(
        name=facts["name"],
        price=Decimal(facts["price"]),
        original_price=Decimal(facts["original_price"]) if facts["original_price"] else None,
        unit=facts["unit"],
        key_features=tuple(facts["key_features"]),
        allowed_claims=tuple(facts["allowed_claims"]),
    )
    return Case(row["id"], row["words"], row["said"], row["brief"], product, Brand(facts["brand"]))


# --- the AI services ----------------------------------------------------------------------------------------------


class _Replies(list[str]):
    """The names of the services that replied, in order, and why replies were sent back."""

    def __init__(self) -> None:
        super().__init__()
        self.refused: list[str] = []


class _Watched:
    """A service that notes, for each reply, that it came from here."""

    def __init__(self, provider: Provider, replies: _Replies) -> None:
        self._provider, self._replies = provider, replies
        self.name = provider.name

    def complete(self, prompt: str) -> str:
        if prompt.startswith(REFUSED):  # the router says why it asks again
            self._replies.refused.append(prompt.removeprefix(REFUSED).partition(". Answer it again")[0])
        reply = self._provider.complete(prompt)
        self._replies.append(self.name)
        return reply


class Services:
    """The AI services of a run, with one count of calls for all briefs.

    Args:
        providers: The services, in the order they are tried.
        budgets: The most calls to each, by name; a name that is missing has no limit.
    """

    def __init__(self, providers: Iterable[Provider], budgets: Mapping[str, int]) -> None:
        """Start with nothing used."""
        self._providers, self._budgets = list(providers), budgets
        self._calls = CallsInMemory()

    def router(self) -> tuple[AiRouter, _Replies]:
        """A router in which every service is in good health, and what its replies are noted in."""
        replies = _Replies()
        watched = [_Watched(provider, replies) for provider in self._providers]
        chains = {task: watched for task in (AiTask.COPY, AiTask.BRIEF, AiTask.PLAN)}
        return AiRouter(chains, self._budgets, calls=self._calls), replies


def _outcome(source: str, replies: Sequence[str]) -> str:
    if not replies:
        return "no_reply"
    if source == CopySource.BASIC:
        return "basic"
    if len(replies) == 1:
        return "first"
    return "repaired" if list(replies) == [source, source] else "later"


# --- the steps ----------------------------------------------------------------------------------------------------


@dataclass
class StepResult:
    """What one step made of one brief.

    Attributes:
        name: The step.
        outcome: One of OUTCOMES for an AI step, else `ok` or `failed`.
        seconds: How long it took.
        source: Who did it: a service, or `basic`.
        problem: Why it failed, or what was refused on the way.
        found: What it read or wrote.
        reading: For a step that reads the words: how that compares with what they say.
        design: For the plan: the whole of it, to be read by a person.
    """

    name: str
    outcome: str
    seconds: float = 0.0
    source: str = CopySource.BASIC
    problem: str = ""
    found: dict[str, str] = field(default_factory=dict)
    reading: Reading | None = None
    design: dict[str, Any] | None = None


@dataclass(frozen=True)
class Reading:
    """Fields read correctly, fields that were said but not found, and fields with a wrong or unsaid value."""

    right: int
    missed: list[str]
    wrong: list[str]


def compare(said: Mapping[str, str], found: Mapping[str, object]) -> Reading:
    """Compare a reading of the words with what they say.

    A language nobody asked for is no mistake: the app may take that of the words. An offer is right when it has the
    words of the expected one, or is a part of it.
    """
    right, missed, wrong = 0, [], []
    for name in BriefField:
        expected, value = said.get(name), found.get(name)
        if value is None:
            if expected is not None:
                missed.append(name.value)
        elif expected is not None and _same(name, expected, value):
            right += 1
        elif expected is not None or name != BriefField.LANGUAGE:
            wrong.append(name.value)
    return Reading(right, missed, wrong)


def _same(name: BriefField, expected: str, value: object) -> bool:
    if name in (BriefField.PRICE, BriefField.ORIGINAL_PRICE):
        return Decimal(expected) == value
    one, other = expected.casefold(), str(value).casefold()
    return one == other or (name == BriefField.OFFER and (one in other or other in one))


def read_by_rules(case: Case) -> StepResult:
    """The plain rules read the seller's words."""
    found = _filled(basic_draft(case.words, case.product.currency).values())
    return StepResult("rules", "ok", found=_texts(found), reading=compare(case.said, found))


def read_by_ai(case: Case, services: Services) -> StepResult:
    """An AI reads the seller's words; without a valid reply the rules do, as in the app."""
    router, replies = services.router()
    draft, source = read_words(router, case.words, case.product.currency)
    found = _filled(draft.values())
    outcome = _outcome(source, replies)
    return StepResult("draft", outcome, source=source, found=_texts(found), reading=compare(case.said, found))


def write_copy(case: Case, services: Services) -> StepResult:
    """An AI writes the four texts; without a valid reply they are the app's basic text."""
    router, replies = services.router()
    writers = router.writers(AiTask.COPY, CopyReply)
    copy = generate_copy(facts_from_product(case.product, case.brand), writers, case.brief["language"])
    refused = [f"{issue.field}: {issue.code} {issue.found!r}" for issue in copy.issues]
    problem = "; ".join([*copy.warnings, *refused])
    return StepResult("copy", _outcome(copy.source, replies), source=copy.source, problem=problem, found=copy.fields())


def make_design(case: Case, services: Services) -> StepResult:
    """An AI plans three variants; without a valid reply the rules do, as in the app."""
    router, replies = services.router()
    brief = case.brief
    ends = brief.get("offer_ends_on")
    wanted = PlanInput(
        facts=facts_from_product(case.product, case.brand),
        goal=brief["goal"],
        buyers=Buyers(segment=brief["segment"]),
        occasion=brief.get("occasion"),
        offer_text=brief.get("offer_text", ""),
        offer_ends_on=date.fromisoformat(ends) if ends else None,
        notes=brief.get("notes", ""),
        language=brief["language"],
        size=brief["size"],
    )
    design, source = make_plan(router, wanted)
    first = design.variants[0]
    copy = first.copy_bn if brief["language"] == Language.BN else first.copy_en
    texts = {name: getattr(copy, name) for name in ("headline", "tagline", "description", "cta")}
    return StepResult(
        "plan",
        _outcome(source, replies),
        source=source,
        problem=" | ".join(replies.refused),
        found=texts,
        design=design.model_dump(mode="json"),
    )


def draw(case: Case, texts: dict[str, str], template: str) -> StepResult:
    """The ad with these texts and the one arrangement of today's create page, in the brief's format."""
    return _drawn(
        case,
        lambda _: [
            build_scene(
                case.product,
                case.brand,
                size=case.brief["size"],
                template=template,
                background=None,
                language=case.brief["language"],
                texts=texts,
                copy_source=CopySource.MIXED,
            )
        ],
    )


def draw_plan(case: Case, design: dict[str, Any]) -> StepResult:
    """The three variants of a plan, each in its own arrangement and on a background that needs no AI."""
    plan = DesignSpec.model_validate(design)

    def scenes(store: LocalStorage) -> list[dict[str, Any]]:
        service = BackgroundService(_no_database, store, AiRouter({}, {}), Settings(_env_file=None), LIBRARY)
        return [
            variant_scene(plan, number, case.product, case.brand, copy_source=CopySource.MIXED)
            | {"background": backdrop.key}
            for number, backdrop in enumerate(service.choose(0, plan))
        ]

    return _drawn(case, scenes)


def _no_database() -> UnitOfWork:
    raise RuntimeError("without a painter nothing is counted")


def _drawn(case: Case, scenes: Callable[[LocalStorage], list[dict[str, Any]]]) -> StepResult:
    """Draw the scenes and look at the size of each picture."""
    photo = product_photo()
    if not can_read_photo(photo):  # the renderer would draw a placeholder
        return StepResult("render", "failed", problem="the photo cannot be read")
    wanted, problems = SIZES[case.brief["size"]][:2], []
    try:
        with TemporaryDirectory() as folder:
            store = LocalStorage(folder)
            store.put(PHOTO_KEY, photo)
            for scene in scenes(store):
                with Image.open(io.BytesIO(render_scene(scene, store))) as picture:
                    if picture.size != wanted:
                        problems.append(f"the picture is {picture.size}, not {wanted}")
    except SceneError as exc:
        problems.append(str(exc))
    return StepResult("render", "failed" if problems else "ok", problem="; ".join(problems))


@lru_cache(maxsize=1)
def product_photo() -> bytes:
    """A drawn stand-in for a product photo; no real picture is in the set."""
    photo = Image.linear_gradient("L").resize((1200, 1200)).convert("RGB")
    ImageDraw.Draw(photo).rounded_rectangle(
        (300, 250, 900, 950), radius=60, fill="#b5562f", outline="#5c2a17", width=12
    )
    out = io.BytesIO()
    photo.save(out, "JPEG", quality=90)
    return out.getvalue()


def _filled(values: Mapping[str, object]) -> dict[str, object]:
    return {name: value for name, value in values.items() if value is not None}


def _texts(values: Mapping[str, object]) -> dict[str, str]:
    return {name: str(value) for name, value in values.items()}


# --- the run ------------------------------------------------------------------------------------------------------


@dataclass
class CaseResult:
    """What the steps made of one brief."""

    id: str
    steps: list[StepResult]


def run_case(case: Case, services: Services, template: str, asked: Sequence[str] = AI_STEPS) -> CaseResult:
    """Send one brief through every step; of the AI steps only those asked for."""
    ai_steps = {"draft": read_by_ai, "copy": write_copy, "plan": make_design}
    steps = [_timed(lambda: read_by_rules(case))]
    for name in (name for name in AI_STEPS if name in asked):
        steps.append(_timed(partial(ai_steps[name], case, services)))
    last = steps[-1]
    if last.design is not None:
        steps.append(_timed(partial(draw_plan, case, last.design)))
    elif last.name in WRITERS:
        steps.append(_timed(partial(draw, case, last.found, template)))
    return CaseResult(case.id, steps)


def _timed(step: Callable[[], StepResult]) -> StepResult:
    started = time.perf_counter()
    result = step()
    result.seconds = round(time.perf_counter() - started, 4)
    return result


# --- the numbers --------------------------------------------------------------------------------------------------


def valid_rate(outcomes: Sequence[str]) -> float | None:
    """The share that was valid at first or after one repair, of the briefs that got a reply; None when none did."""
    answered = [outcome for outcome in outcomes if outcome != "no_reply"]
    return sum(outcome in VALID for outcome in answered) / len(answered) if answered else None


def percentile(seconds: Sequence[float], percent: int) -> float | None:
    """The measured time that this share of the briefs did not exceed (nearest rank); None without a time."""
    if not seconds:
        return None
    return sorted(seconds)[math.ceil(len(seconds) * percent / 100) - 1]


def verdict(value: float | None, reached: Callable[[float], bool], *, real: bool) -> str:
    """Whether a target is met. The stand-in says nothing about a real AI, so it never meets one."""
    if value is None or not real:
        return "cannot say"
    return "met" if reached(value) else "not met"


def _steps(results: Sequence[CaseResult], name: str) -> list[StepResult]:
    return [step for result in results for step in result.steps if step.name == name]


def render_summary(results: Sequence[CaseResult], total: int, services: Sequence[str], *, real: bool) -> str:
    """The summary as Markdown."""
    who = ", ".join(services) if real else "the stand-in AI (no network); its numbers say nothing about a real one"
    lines = ["# Evaluation of the briefs", "", f"{len(results)} of {total} briefs, written by {who}.", ""]

    lines += [f"| AI step | {' | '.join(OUTCOMES)} | valid | by |", "|---|" + "---|" * (len(OUTCOMES) + 2)]
    for name in AI_STEPS:
        steps = _steps(results, name)
        counts = Counter(step.outcome for step in steps)
        sources = ", ".join(f"{source} {count}" for source, count in Counter(step.source for step in steps).items())
        cells = " | ".join(str(counts[outcome]) for outcome in OUTCOMES)
        lines.append(f"| {name} | {cells} | {_percent(valid_rate([step.outcome for step in steps]))} | {sources} |")

    lines += ["", "| Reading the words | right | missed | wrong |", "|---|---|---|---|"]
    for name in ("rules", "draft"):
        # A draft that fell back to the rules would count their reading as the AI's.
        kept = [step for step in _steps(results, name) if name == "rules" or step.source != CopySource.BASIC]
        readings = [step.reading for step in kept if step.reading]
        missed = Counter(one for reading in readings for one in reading.missed)
        wrong = Counter(one for reading in readings for one in reading.wrong)
        right = sum(reading.right for reading in readings)
        lines.append(f"| {name} ({len(readings)} briefs) | {right} | {_counted(missed)} | {_counted(wrong)} |")

    # A step that no service answered is over at once; it would make the AI look fast.
    times = {
        name: [step.seconds for step in _steps(results, name) if step.outcome != "no_reply"]
        for name in ("rules", *AI_STEPS, "render")
    }
    writer = next((name for name in reversed(WRITERS) if _steps(results, name)), WRITERS[-1])
    ads = zip(_steps(results, writer), _steps(results, "render"), strict=False)  # a draft alone makes no ad
    ad = f"ad ({writer} and render)"
    times[ad] = [texts.seconds + picture.seconds for texts, picture in ads if texts.outcome != "no_reply"]
    lines += ["", "| Seconds | half | 95 of 100 | longest |", "|---|---|---|---|"]
    for name, seconds in times.items():
        lines.append(f"| {name} | {' | '.join(_seconds(percentile(seconds, share)) for share in (50, 95, 100))} |")

    slowest = percentile(times[ad], 95)
    lines += ["", "| Target of P5 | measured | |", "|---|---|---|"]
    for name in WRITERS:
        valid = valid_rate([step.outcome for step in _steps(results, name)])
        lines.append(
            f"| {name} valid at first or after one repair: {VALID_TARGET:.0%} | {_percent(valid)} | "
            f"{verdict(valid, lambda rate: rate >= VALID_TARGET, real=real)} |"
        )
    lines.append(
        f"| 95 of 100 ads in less than {SECONDS_TARGET:.0f} s | {_seconds(slowest)} | "
        f"{verdict(slowest, lambda seconds: seconds < SECONDS_TARGET, real=real)} |"
    )

    failed = [(result.id, step.problem) for result in results for step in result.steps if step.outcome == "failed"]
    lines += ["", f"Ads that could not be drawn: {len(failed)}", *(f"- {name}: {problem}" for name, problem in failed)]
    return "\n".join(lines) + "\n"


def _percent(rate: float | None) -> str:
    return "-" if rate is None else f"{rate:.1%}"


def _seconds(value: float | None) -> str:
    return "-" if value is None else f"{value:.2f}"


def _counted(names: Counter[str]) -> str:
    details = ", ".join(f"{name} {count}" for name, count in names.most_common())
    return f"{names.total()} ({details})" if names else "0"


# --- the command --------------------------------------------------------------------------------------------------


def real_settings() -> AiSettings:
    """The AI settings of the environment and .env."""
    return AiSettings()


def main(argv: Sequence[str] | None = None) -> int:
    """Run the briefs, write both reports and return the exit code."""
    parser = argparse.ArgumentParser(description="Measure the app's ad steps with the 50 briefs.")
    parser.add_argument("--real", action="store_true", help="ask the AI services that have a key (uses their quota)")
    parser.add_argument("--limit", type=int, help="only the first N briefs")
    parser.add_argument("--pause", type=float, default=PAUSE, help="seconds between briefs in a real run")
    parser.add_argument("--out", type=Path, default=REPORTS, help="folder for the reports")
    parser.add_argument("--ask", nargs="+", choices=AI_STEPS, default=AI_STEPS, help="only these AI steps")
    options = parser.parse_args(argv)

    ai = real_settings() if options.real else AiSettings(_env_file=None, fake=True)
    providers = providers_from_settings(ai)
    if options.real and (ai.fake or not providers):
        print("evaluate: no AI service has a key, or AI_FAKE is on; nothing was measured", file=sys.stderr)
        return NO_KEY
    services = Services(providers, daily_budgets(ai))
    cases = load_cases()[: options.limit]
    templates = list(Template)
    results: list[CaseResult] = []
    log = logging.getLogger("app")
    level = log.level
    log.setLevel(logging.ERROR)  # every fallback is in the report
    try:
        for number, case in enumerate(cases):
            if options.real and number:
                time.sleep(options.pause)
            results.append(run_case(case, services, templates[number % len(templates)], options.ask))
            print(f"  {case.id}: {', '.join(f'{step.name} {step.outcome}' for step in results[-1].steps)}", flush=True)
    finally:  # a stopped run keeps what it measured: the quota is spent
        log.setLevel(level)
        names = [provider.name for provider in providers]
        summary = render_summary(results, len(cases), names, real=options.real)
        options.out.mkdir(parents=True, exist_ok=True)
        report = {"real": options.real, "services": names, "briefs": [asdict(result) for result in results]}
        (options.out / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        (options.out / "summary.md").write_text(summary, encoding="utf-8")
    print(f"\n{summary}")
    return 1 if any(step.outcome == "failed" for result in results for step in result.steps) else 0


if __name__ == "__main__":
    sys.exit(main())
