"""The part of the playbook that fits one brief. The AI chooses from it; the rules take the first ones."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Protocol, TypeVar

from app.ai.planner.inputs import Buyers, PlanInput, reading_level
from app.ai.planner.spec import BRAND_COLOURS
from app.ai.playbook.model import (
    Archetype,
    Decoration,
    Goal,
    Look,
    Occasion,
    Playbook,
    ReadingRule,
    Segment,
    TypePair,
    Words,
)
from app.domain.palette import MAX_SWATCHES, Palette, derive_palette
from app.domain.phrases import has_phrase

FESTIVE_LOOK = "festive"


class _Entry(Protocol):
    @property
    def id(self) -> str: ...


E = TypeVar("E", bound=_Entry)


@dataclass(frozen=True)
class Options:
    """What may be chosen for a brief, the best one first.

    Attributes:
        playbook: The version it comes from.
        goal: The ad's goal.
        segment: The group of buyers, for an own audience the nearest one.
        reading: How much text the buyers read.
        occasion: The festival or season.
        archetypes: Arrangements that suit the goal; at least three.
        looks: Looks for a brand without colours of its own, else none.
        type_pairs: Font pairs.
        cta: Texts for the button.
        swatches: The brand's colours.
    """

    playbook: Playbook
    goal: Goal
    segment: Segment
    reading: ReadingRule
    occasion: Occasion | None
    archetypes: tuple[Archetype, ...]
    looks: tuple[Look, ...]
    type_pairs: tuple[TypePair, ...]
    cta: tuple[Words, ...]
    swatches: tuple[str, ...]

    @property
    def palettes(self) -> tuple[str, ...]:
        """The ids of the palettes: the brand's own, or the looks."""
        return tuple(look.id for look in self.looks) or (BRAND_COLOURS,)

    def colours(self, palette: str) -> Palette:
        """The colours of one of `palettes`, with those of the occasion blended in."""
        swatches = self.swatches if palette == BRAND_COLOURS else _entry(self.looks, palette).swatches
        occasion = self.occasion.swatches if self.occasion else ()
        return derive_palette(swatches, self.playbook.palette_rules, occasion)


def options_for(wanted: PlanInput, playbook: Playbook) -> Options:
    """The choices for this brief. What the brand has decided itself is not a choice."""
    goal = _entry(playbook.goals, wanted.goal)
    segment = _segment(wanted.buyers, playbook)
    occasion = _entry(playbook.occasions, wanted.occasion) if wanted.occasion else None
    swatches = wanted.brand.swatches[:MAX_SWATCHES]
    looks = _looks(segment, playbook, festive=occasion is not None)
    never = wanted.brand.words_never
    allowed = tuple(one for one in goal.cta if not any(has_phrase(f"{one.en} {one.bn}", word) for word in never))
    return Options(
        playbook=playbook,
        goal=goal,
        segment=segment,
        reading=playbook.copy_rules.reading_levels[reading_level(wanted.buyers, segment.reading_level)],
        occasion=occasion,
        archetypes=_archetypes(segment, goal, playbook, festive=occasion is not None),
        looks=() if swatches else looks,
        type_pairs=_type_pairs(wanted, looks, playbook),
        cta=allowed or goal.cta,  # an ad needs a button
        swatches=swatches,
    )


def _entry(entries: Iterable[E], wanted: str) -> E:
    return next(one for one in entries if one.id == wanted)


def _segment(buyers: Buyers, playbook: Playbook) -> Segment:
    if buyers.segment:
        return _entry(playbook.segments, buyers.segment)
    default = _entry(playbook.segments, playbook.defaults.segment)
    groups = [default, *(one for one in playbook.segments if one != default and not one.occasion_only)]
    return max(groups, key=lambda group: _likeness(buyers, group))  # the first of equals, so the default


def _likeness(buyers: Buyers, group: Segment) -> float:
    """How well a group stands for an own audience: place and spending count most, then interests and age."""
    interests = {one.casefold() for one in buyers.interests}
    shared = interests & {one.replace("_", " ") for one in group.interests}
    years = min(buyers.age_max, group.age_max) - max(buyers.age_min, group.age_min)
    return (
        2 * (buyers.location in group.locations)
        + 2 * (buyers.spending in group.spending)
        + len(shared)
        + max(years, 0) / (group.age_max - group.age_min or 1)
    )


def _archetypes(segment: Segment, goal: Goal, playbook: Playbook, *, festive: bool) -> tuple[Archetype, ...]:
    suited = [
        one
        for one in playbook.archetypes
        if goal.id in one.goals and (festive or one.decoration != Decoration.FESTIVAL_FRAME)
    ]
    first = [one for name in segment.archetypes for one in suited if one.id == name]
    return tuple([*first, *(one for one in suited if one not in first)])


def _looks(segment: Segment, playbook: Playbook, *, festive: bool) -> tuple[Look, ...]:
    names = [*segment.looks, *([FESTIVE_LOOK] if festive else [])]
    return tuple(_entry(playbook.looks, name) for name in dict.fromkeys(names))


def _type_pairs(wanted: PlanInput, looks: Sequence[Look], playbook: Playbook) -> tuple[TypePair, ...]:
    if wanted.brand.type_pair:
        return (_entry(playbook.type_pairs, wanted.brand.type_pair),)
    traits = set(wanted.brand.traits)
    names = [one.id for one in playbook.type_pairs if traits & set(one.traits)]
    names += [name for look in looks for name in look.type_pairs]
    return tuple(_entry(playbook.type_pairs, name) for name in dict.fromkeys(names))
