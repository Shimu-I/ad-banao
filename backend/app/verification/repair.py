"""Repairs what the checks find, in at most two rounds (P6-04, ADR 0059).

Every fix is tried on a copy: the ad is drawn and checked again, and the fix is kept only when fewer problems are left.
Nothing is saved here, and nothing is approved: a repaired ad is a new version that a person still has to look at.
"""

from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Any

from app.domain.ads import TEXT_FIELDS
from app.domain.catalog import CopySource
from app.domain.check_rules import RuleDefinition
from app.verification.rules import ISSUE, REGISTRY, VERIFIED, Finding, FixableRule, Rule, RuleContext, run_rules
from app.verification.rules.base import NewWords, RedrawRule, WordsRule
from app.verification.rules.readability import TextContrast

MAX_ROUNDS = 2
BY_RULES = "rules"
"""`fixed_by` of a fix that no AI wrote."""


@dataclass(frozen=True)
class Judge:
    """Says what is wrong with a scene.

    Attributes:
        look: Draws a scene and gathers what the rules need to judge it.
        definitions: The rows of check_rules.
        rules: The built rules.
        draw: As look, but always of a new drawing. look may judge the saved picture of a scene that did not change;
            without draw such a picture is never drawn again.
    """

    look: Callable[[dict[str, Any]], RuleContext]
    definitions: Sequence[RuleDefinition]
    rules: Sequence[Rule] = REGISTRY
    draw: Callable[[dict[str, Any]], RuleContext] | None = None

    def see(self, scene: dict[str, Any], *, anew: bool = False) -> tuple[RuleContext, list[Finding]]:
        """What the rules were given, and what they found; anew for a new drawing of an unchanged scene."""
        ctx = (self.draw or self.look)(scene) if anew else self.look(scene)
        return ctx, run_rules(ctx, self.definitions, self.rules)


@dataclass(frozen=True)
class Repaired:
    """The result of repair().

    Attributes:
        scene: The repaired scene, or the given one when nothing helped.
        changed: Whether the ad needs a new picture: the scene is another one, or the saved picture was wrong.
        before: What was found at first; the repaired problems say by whom (`fixed_by`).
        findings: What is found on the repaired scene.
    """

    scene: dict[str, Any]
    changed: bool
    before: tuple[Finding, ...]
    findings: tuple[Finding, ...]

    @property
    def fixed(self) -> tuple[Finding, ...]:
        """The problems that are gone."""
        return tuple(one for one in self.before if one.fixed_by)


def repair(
    scene: dict[str, Any],
    judge: Judge,
    *,
    only: Collection[str] | None = None,
    write: Callable[[], NewWords] | None = None,
) -> Repaired:
    """Fix what can be fixed.

    Args:
        scene: The saved ad.
        judge: Checks each attempt.
        only: The codes of the rules to fix; None for all.
        write: Makes new words from the facts. Called at most once, and only when a fix needs them.
    """
    wanted = [one for one in judge.rules if isinstance(one, FixableRule) and (only is None or one.code in only)]
    # The colour after the place, because it depends on the ground; new words last, because a smaller fix may do.
    wanted.sort(key=lambda rule: (isinstance(rule, WordsRule), rule.code == TextContrast.code))
    ctx, before = judge.see(scene)
    findings, words = before, ctx.words
    now, fixed_by, redrawn = scene, dict[str, str](), False
    for _ in range(MAX_ROUNDS):
        helped = False
        for rule in wanted:
            if not any(one.rule == rule.code and one.result == ISSUE for one in findings):
                continue
            if words is None and write is not None and isinstance(rule, WordsRule) and rule.wants_words(ctx):
                words = write()
            ctx = replace(ctx, words=words)
            changes = rule.fix(ctx) or {}
            candidate = {**now, **changes}
            redraw = candidate == now
            if redraw and not (judge.draw and isinstance(rule, RedrawRule) and rule.wants_redraw(ctx)):
                continue
            seen, left = judge.see(candidate, anew=redraw)
            if _score(left) >= _score(findings):
                continue
            now, ctx, findings, helped = candidate, seen, left, True
            redrawn = redrawn or redraw
            fixed_by[rule.code] = _writer(rule, changes, words)
        if not helped:
            break
    remaining = {_problem(one) for one in findings if one.result == ISSUE}
    marked = tuple(
        replace(one, fixed_by=fixed_by.get(one.rule, BY_RULES))
        if fixed_by and one.result == ISSUE and _problem(one) not in remaining
        else one
        for one in before
    )
    return Repaired(now, redrawn or now != scene, marked, tuple(findings))


def _score(findings: Iterable[Finding]) -> tuple[int, int]:
    """Problems that block count first, then all of them."""
    open_ones = [one for one in findings if one.result != VERIFIED]
    return sum(one.blocking for one in open_ones), len(open_ones)


def _writer(rule: Rule, changes: dict[str, Any], words: NewWords | None) -> str:
    if words is None or words.source == CopySource.BASIC or not isinstance(rule, WordsRule):
        return BY_RULES
    return words.source if any(name in changes for name in TEXT_FIELDS) else BY_RULES


def _problem(finding: Finding) -> tuple[str, str, str]:
    return finding.rule, finding.code, repr(sorted(finding.evidence.items()))
