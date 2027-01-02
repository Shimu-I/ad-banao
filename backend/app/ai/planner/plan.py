"""Plans a brief with one question to the AI, checks the answer, and has rules for when no AI gives a good one."""

import logging
import re
from collections.abc import Iterable, Mapping
from dataclasses import asdict, replace

from app.ai.planner.inputs import PlanInput, reading_level
from app.ai.planner.library import MOTIFS
from app.ai.planner.options import Options, options_for
from app.ai.planner.prompt import plan_prompt
from app.ai.planner.spec import (
    MAX_BACKGROUND_PROMPT,
    MAX_REASON,
    MAX_TAG,
    MAX_TAGS,
    AdCopy,
    Background,
    DesignSpec,
    PaletteRoles,
    Rationale,
    Strategy,
    Variant,
)
from app.ai.playbook.loader import load_playbook
from app.ai.playbook.model import Words
from app.ai.router import AiRequest, AiRouter, AiTask
from app.ai.schemas import BackgroundReply, PlanCopyReply, PlanReply, VariantReply
from app.domain.ai_background import names_object
from app.domain.catalog import VARIANTS, AdSize, BackgroundSource, CopySource, GoalId, Language, OccasionId, SegmentId
from app.domain.generation import ProviderError, basic_copy
from app.domain.grounding import Facts, check_generated_text
from app.domain.phrases import has_phrase

MAX_PROBLEMS = 8  # told to the AI at once
BADGE_LENGTH = 20
TEXTS = ("headline", "tagline", "description")
_BANGLA_LETTER = re.compile(r"[\u0985-\u09b9\u09dc-\u09df]")
_BANGLA_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_NEWS = {GoalId.LAUNCH: Words(en="New", bn="নতুন"), GoalId.RESTOCK: Words(en="Back in stock", bn="আবার স্টকে")}
_NAMED = {"invented_number", "risky_claim"}  # what was found is a number, or a phrase of our own list
_NOT_FOR_REASONS = {"invented_number", "invented_contact", "inappropriate_language"}
_BACKGROUND_REASONS = {
    BackgroundSource.LIBRARY: Words(en="A ready picture keeps the product clear.", bn="তৈরি ছবিতে পণ্যটি স্পষ্ট থাকে।"),
    BackgroundSource.GENERATED: Words(en="A picture made for this ad.", bn="এই বিজ্ঞাপনের জন্য বানানো ছবি।"),
    BackgroundSource.PROCEDURAL: Words(
        en="Plain colours leave the attention on the product.", bn="সাদামাটা রঙে নজর পণ্যেই থাকে।"
    ),
}

logger = logging.getLogger(__name__)


def make_plan(router: AiRouter, wanted: PlanInput) -> tuple[DesignSpec, str]:
    """Three variants for the brief and who planned them: an AI provider, or "basic" for the rules.

    A reply that breaks a rule is sent back once with the reasons; then the next provider is asked.
    """
    options = options_for(wanted, load_playbook())

    def check(reply: PlanReply) -> None:
        if problems := problems_of(reply, wanted, options):
            raise ProviderError("; ".join(problems[:MAX_PROBLEMS]))

    try:
        answer = router.run(AiTask.PLAN, AiRequest(plan_prompt(wanted, options)), PlanReply, check)
    except ProviderError as exc:
        logger.warning("No AI planned the ad, plain rules did: %s", exc)
        return _spec(_rules_reply(wanted, options), wanted, options), CopySource.BASIC
    return _spec(answer.value, wanted, options), answer.provider


# --- checking a reply ---------------------------------------------------------------------------------------------


def problems_of(reply: PlanReply, wanted: PlanInput, options: Options) -> list[str]:
    """Why a reply cannot be used, each with its place; empty when it can.

    Only a number or a banned phrase is repeated from the reply, never other words of it.
    """
    chosen = {
        "archetype_id": {one.id for one in options.archetypes},
        "palette": set(options.palettes),
        "type_pair": {one.id for one in options.type_pairs},
        "cta": {one.en for one in options.cta},
    }
    problems = [
        f"variants.{number}.{name}: not one of the choices"
        for number, variant in enumerate(reply.variants)
        for name, allowed in chosen.items()
        if getattr(variant, name) not in allowed
    ]
    if len({variant.archetype_id for variant in reply.variants}) < len(reply.variants):
        problems.append("each variant needs a different archetype_id")
    for number, variant in enumerate(reply.variants):
        for language, copy in ((Language.EN, variant.copy_en), (Language.BN, variant.copy_bn)):
            found = _copy_problems(copy, language, wanted, options)
            problems += [f"variants.{number}.copy_{language}.{problem}" for problem in found]
    return problems


def _copy_problems(copy: PlanCopyReply, language: Language, wanted: PlanInput, options: Options) -> list[str]:
    texts, facts = {name: getattr(copy, name) for name in TEXTS}, wanted.all_facts()
    rules = options.playbook.copy_rules
    problems = [
        f"{issue.field}: {issue.code}" + (f" ({issue.found})" if issue.code in _NAMED else "")
        for issue in check_generated_text(texts, facts)
    ]
    word_limits = {"headline": options.reading.headline_words, "tagline": options.reading.tagline_words}
    for name, text in texts.items():
        if len(text) > rules.max_characters[name]:
            problems.append(f"{name}: {len(text)} characters, at most {rules.max_characters[name]}")
        if name in word_limits and (count := _words_in(text)) > word_limits[name]:
            problems.append(f"{name}: {count} words, at most {word_limits[name]}")
        if any(has_phrase(text, word) for word in wanted.brand.words_never):
            problems.append(f"{name}: a word the brand never uses")
        if language == Language.BN and name != "tagline" and not _BANGLA_LETTER.search(text):
            problems.append(f"{name}: not in Bangla")
    return problems


def _words_in(text: str) -> int:
    """How many words a reader sees; a dash that stands alone is none."""
    return sum(any(letter.isalnum() for letter in word) for word in text.split())


# --- from a reply to the design -----------------------------------------------------------------------------------


def _spec(reply: PlanReply, wanted: PlanInput, options: Options) -> DesignSpec:
    """Add what code decides: colours, badge, the brand's own words, and a reason where the reply has no usable one."""
    segment, goal = options.segment.label, options.goal.label
    angle = Words(en=f"{goal.en}: {segment.en}", bn=f"{goal.bn}: {segment.bn}")
    return DesignSpec(
        playbook_version=options.playbook.version,
        goal=GoalId(options.goal.id),
        segment=SegmentId(options.segment.id),
        occasion=OccasionId(options.occasion.id) if options.occasion else None,
        language=Language(wanted.language),
        size=AdSize(wanted.size),
        reading_level=reading_level(wanted.buyers, options.segment.reading_level),
        strategy=Strategy(
            angle=_reason(reply.strategy.angle, angle, wanted),
            message=_reason(reply.strategy.message, Words(en=wanted.facts.name, bn=wanted.facts.name), wanted),
        ),
        variants=tuple(_variant(one, wanted, options) for one in reply.variants),
    )


def _variant(reply: VariantReply, wanted: PlanInput, options: Options) -> Variant:
    background = _background(reply, options)
    cta = next(one for one in options.cta if one.en == reply.cta)
    return Variant(
        archetype_id=reply.archetype_id,
        palette=reply.palette,
        palette_roles=PaletteRoles(**asdict(options.colours(reply.palette))),
        type_pair=reply.type_pair,
        copy_en=_copy(reply.copy_en, cta.en, Language.EN, wanted),
        copy_bn=_copy(reply.copy_bn, cta.bn, Language.BN, wanted),
        background=background,
        rationale=_rationale(reply, background, wanted, options),
    )


def _copy(reply: PlanCopyReply, cta: str, language: Language, wanted: PlanInput) -> AdCopy:
    return AdCopy(
        headline=reply.headline,
        tagline=reply.tagline,
        description=_with_brand_words(reply, language, wanted),
        cta=cta,
        badge=_badge(wanted, language),
    )


def _with_brand_words(copy: PlanCopyReply, language: Language, wanted: PlanInput) -> str:
    """The description, with each phrase the brand always uses that is nowhere in the texts yet.

    A phrase goes into the text of its own script. One that makes a claim without support in the facts is left out.
    """
    text, stop = copy.description, "।" if language == Language.BN else "."
    longest = load_playbook().copy_rules.max_characters["description"]
    said = " ".join((copy.headline, copy.tagline, copy.description))
    for phrase in wanted.brand.words_always:
        other_script = bool(_BANGLA_LETTER.search(phrase)) != (language == Language.BN)
        if other_script or has_phrase(said, phrase) or check_generated_text({"phrase": phrase}, wanted.all_facts()):
            continue
        longer = f"{text} {phrase.rstrip('.।')}{stop}"
        if len(longer) <= longest:
            text = longer
    return text


def _badge(wanted: PlanInput, language: Language) -> str | None:
    """What the corner mark says: the discount, else a short offer; for a launch or a restock the news."""
    if news := _NEWS.get(GoalId(wanted.goal)):
        badge = _in(news, language)
    elif wanted.goal != GoalId.OFFER:
        return None
    elif percent := wanted.facts.discount_percent:
        number = f"{int(percent)}%"
        badge = f"{number.translate(_BANGLA_DIGITS)} ছাড়" if language == Language.BN else f"{number} off"
    else:
        badge = wanted.offer_text if len(wanted.offer_text) <= BADGE_LENGTH else ""
    return None if not badge or any(has_phrase(badge, word) for word in wanted.brand.words_never) else badge


def _background(reply: VariantReply, options: Options) -> Background:
    """The reply's background; its words are only used to find or paint a picture, so bad ones are just replaced."""
    usual = _usual_background(reply.palette, options, reply.background.source)
    tags = (re.sub(r"[^a-z0-9 -]", "", tag.lower()).strip(" -") for tag in reply.background.tags)
    known = tuple(dict.fromkeys(tag for tag in tags if 0 < len(tag) <= MAX_TAG))[:MAX_TAGS]
    prompt = " ".join(reply.background.prompt.split())
    nothing = Facts(name="", price=None, original_price=None, currency="BDT", unit=None)
    usable = (
        0 < len(prompt) <= MAX_BACKGROUND_PROMPT
        and not names_object(prompt)
        and not check_generated_text({"prompt": prompt}, nothing)
    )
    return Background(
        source=reply.background.source, tags=known or usual.tags, prompt=prompt if usable else usual.prompt
    )


def _usual_background(palette: str, options: Options, source: BackgroundSource) -> Background:
    look = next((one for one in options.looks if one.id == palette), None)
    names = [options.occasion.label.en if options.occasion else "", look.label.en if look else "", "plain"]
    words = [name.lower() for name in names if name]
    mood = MOTIFS.get(options.occasion.id if options.occasion else palette, ("soft even light", ()))[0]
    return Background(source=source, tags=tuple(words), prompt=f"Calm empty backdrop, {mood}")


def _rationale(reply: VariantReply, background: Background, wanted: PlanInput, options: Options) -> Rationale:
    archetype = next(one.label for one in options.archetypes if one.id == reply.archetype_id)
    fonts = next(one.label for one in options.type_pairs if one.id == reply.type_pair)
    look = next((one.label for one in options.looks if one.id == reply.palette), None)
    goal, segment = options.goal.label, options.segment.label
    usual: Mapping[str, Words] = {
        "layout": Words(
            en=f'"{archetype.en}" suits the goal "{goal.en}".',
            bn=f"“{goal.bn}” লক্ষ্যের সঙ্গে “{archetype.bn}” বিন্যাসটি মানায়।",
        ),
        "palette": Words(
            en=f'The colours "{look.en}" suit {segment.en.lower()}.',
            bn=f"“{look.bn}” রং {segment.bn} দলের সঙ্গে মানায়।",
        )
        if look
        else Words(en="Your brand's own colours.", bn="আপনার ব্র্যান্ডের নিজের রং।"),
        "fonts": Words(en=f'The fonts "{fonts.en}" are easy to read.', bn=f"“{fonts.bn}” ফন্ট সহজে পড়া যায়।"),
        "background": _BACKGROUND_REASONS[background.source],
    }
    return Rationale(**{name: _reason(getattr(reply.why, name), words, wanted) for name, words in usual.items()})


def _reason(text: str, usual: Words, wanted: PlanInput) -> str:
    """The AI's reason, unless it is empty, too long or has something nobody told it. Then our own."""
    reason = " ".join(text.split())
    found = {issue.code for issue in check_generated_text({"reason": reason}, wanted.all_facts())}
    if reason and len(reason) <= MAX_REASON and not found & _NOT_FOR_REASONS:
        return reason
    return _in(usual, wanted.reader_language)[:MAX_REASON]


def _in(words: Words, language: str) -> str:
    return words.bn if language == Language.BN else words.en


# --- without an AI ------------------------------------------------------------------------------------------------


def _rules_reply(wanted: PlanInput, options: Options) -> PlanReply:
    """The answer of the rules: the first three arrangements, and the seller's own words. The same one every time."""
    variants = []
    for number, archetype in enumerate(options.archetypes[:VARIANTS]):
        palette = options.palettes[number % len(options.palettes)]
        source = BackgroundSource.PROCEDURAL if number % 2 else BackgroundSource.LIBRARY
        usual = _usual_background(palette, options, source)
        variants.append(
            VariantReply(
                archetype_id=archetype.id,
                palette=palette,
                type_pair=options.type_pairs[number % len(options.type_pairs)].id,
                cta=options.cta[number % len(options.cta)].en,
                copy_en=_rules_copy(wanted, options, Language.EN, number),
                copy_bn=_rules_copy(wanted, options, Language.BN, number),
                background=BackgroundReply(source=source, tags=list(usual.tags), prompt=usual.prompt),
            )
        )
    return PlanReply(variants=variants)


def _rules_copy(wanted: PlanInput, options: Options, language: Language, number: int) -> PlanCopyReply:
    """The product's name, and one of its features or the offer; the variants take turns."""
    never = wanted.brand.words_never
    features = _without(wanted.facts.key_features, never)
    lines = [*_without([wanted.offer_text] if wanted.offer_text else [], never), *features] or [""]
    longest = options.playbook.copy_rules.max_characters
    return PlanCopyReply(
        headline=_shortened(wanted.facts.name, options.reading.headline_words, longest["headline"]),
        tagline=_shortened(lines[number % len(lines)], options.reading.tagline_words, longest["tagline"]),
        description=basic_copy(replace(wanted.facts, key_features=features), language).description,
    )


def _without(texts: Iterable[str], never: Iterable[str]) -> tuple[str, ...]:
    words = tuple(never)
    return tuple(text for text in texts if not any(has_phrase(text, word) for word in words))


def _shortened(text: str, words: int, characters: int) -> str:
    """As many whole words as fit; one that is too long by itself is cut."""
    kept = text.split()[:words]
    while len(kept) > 1 and len(" ".join(kept)) > characters:
        kept.pop()
    return " ".join(kept)[:characters]
