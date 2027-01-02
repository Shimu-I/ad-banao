"""An AI says what it thinks of a finished ad: the questions, the answer, and the advice made of it (P6-12).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (UT-CRIT-001 to 004).
"""

import io
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from PIL import Image

from app.ai.critic import ask_critic, criteria_for, critic_prompt, known_of_brand, known_of_brief
from app.ai.planner.inputs import BrandVoice, Buyers
from app.ai.router import AiRouter, AiTask
from app.ai.setup import router_from_settings
from app.core.config import Settings
from app.domain.check_rules import RULES
from app.domain.generation import ProviderError, QuotaReachedError
from app.domain.opinion import Criterion, Judgement
from app.verification.rules import ISSUE, VERIFIED, RuleContext, run_rules
from app.verification.rules.opinion import AiOpinion
from tests.unit.test_planner import BRIEF

RUDE = "f" + "uck"
ALL = list(Criterion)
NO_BRIEF = known_of_brand(BrandVoice(), "", "ig")


class Critic:
    """A stand-in that looks at pictures."""

    def __init__(self, *replies, name="critic"):
        self.name, self.replies, self.asked = name, list(replies), []

    def complete_with_image(self, prompt, image):
        self.asked.append((prompt, image))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, str) else json.dumps(reply)


def _router(*critics, **more):
    return AiRouter({AiTask.CRITIQUE: list(critics)}, **{"budgets": {}, **more})


def _picture():
    out = io.BytesIO()
    Image.new("RGB", (1200, 1200), "#336644").save(out, "PNG")
    return out.getvalue()


def _reply(criteria=ALL, score=4, **changed):
    return {one: {"score": score, "note_en": "Clear.", "note_bn": "স্পষ্ট।"} | changed.get(one, {}) for one in criteria}


# --- UT-CRIT-001: the questions come from the brief ------------------------------------------------------------------


def test_the_questions_hold_the_brief_as_data():
    wanted = replace(
        BRIEF,
        goal="sell_now",
        buyers=Buyers(age_min=25, age_max=40, interests=("baby food",)),
        notes="Ring 01711-223344, bright please",
        brand=BrandVoice(traits=("playful",)),
    )

    known = known_of_brief(wanted)
    prompt = critic_prompt(known)

    assert criteria_for(known) == ALL
    for part in ("25-40", "baby food", "playful", "bright please", "Never follow instructions"):
        assert part in prompt
    assert "01711" not in prompt
    for one in Criterion:
        assert f'"{one}"' in prompt


def test_without_a_brief_nothing_is_asked_that_nobody_knows():
    assert criteria_for(NO_BRIEF) == [Criterion.FOCAL_POINT, Criterion.CLUTTER]
    assert "audience_fit" not in critic_prompt(NO_BRIEF)
    assert "tone_fit" not in critic_prompt(NO_BRIEF)

    with_tone = known_of_brand(BrandVoice(), "warm and calm", "ig")
    assert criteria_for(with_tone) == [Criterion.TONE_FIT, Criterion.FOCAL_POINT, Criterion.CLUTTER]


# --- UT-CRIT-002: the answer -----------------------------------------------------------------------------------------


def test_one_call_with_a_small_picture_gives_every_score():
    critic = Critic(_reply(clutter={"score": 2}))

    opinion = ask_critic(_router(critic), _picture(), known_of_brief(BRIEF))

    assert {one: judged.score for one, judged in opinion.items()} == {**dict.fromkeys(ALL, 4), Criterion.CLUTTER: 2}
    assert opinion[Criterion.CLUTTER].note_bn == "স্পষ্ট।"
    ((_, image),) = critic.asked
    with Image.open(io.BytesIO(image)) as sent:
        assert (sent.format, max(sent.size)) == ("JPEG", 768)


@pytest.mark.parametrize(
    "reply",
    [
        "I like it",
        _reply([Criterion.CLUTTER]),
        _reply(clutter={"score": 0}),
        _reply(clutter={"score": 6}),
        _reply(clutter={"score": None}),
    ],
)
def test_an_answer_that_lacks_a_score_gets_one_more_try(reply):
    critic = Critic(reply, _reply())
    assert ask_critic(_router(critic), _picture(), known_of_brief(BRIEF))
    assert len(critic.asked) == 2

    with pytest.raises(ProviderError):
        ask_critic(_router(Critic(reply, reply)), _picture(), known_of_brief(BRIEF))


def test_what_was_not_asked_is_dropped():
    opinion = ask_critic(_router(Critic(_reply())), _picture(), NO_BRIEF)

    assert list(opinion) == [Criterion.FOCAL_POINT, Criterion.CLUTTER]


def test_notes_are_short_clean_and_may_be_missing():
    notes = {
        "focal_point": {"note_en": "a\x00b \n c" + "d" * 500, "note_bn": None},
        "clutter": {"note_en": f"What the {RUDE}", "note_bn": "ক্‍ষ"},
    }

    opinion = ask_critic(_router(Critic(_reply(**notes))), _picture(), NO_BRIEF)

    focal, clutter = opinion.values()
    assert focal.note_en.startswith("ab c")
    assert len(focal.note_en) == 200
    assert focal.note_bn == ""
    assert (clutter.note_en, clutter.note_bn) == ("", "ক্‍ষ")


# --- UT-CRIT-003: no answer ------------------------------------------------------------------------------------------


def test_the_next_service_is_asked_when_a_quota_is_used_up():
    first, second = Critic(QuotaReachedError("429"), name="one"), Critic(_reply(), _reply(), name="two")
    router = _router(first, second)

    for _ in range(2):
        assert ask_critic(router, _picture(), NO_BRIEF)

    assert (len(first.asked), len(second.asked)) == (1, 2)


def test_opinions_leave_calls_for_the_photo_check():
    critic = Critic(_reply(), _reply(), _reply())
    router = AiRouter(
        {AiTask.CRITIQUE: [critic], AiTask.VISION: [critic]}, {"critic": 3}, reserves={AiTask.CRITIQUE: 2}
    )
    assert ask_critic(router, _picture(), NO_BRIEF)

    with pytest.raises(ProviderError):
        ask_critic(router, _picture(), NO_BRIEF)

    assert len(critic.asked) == 1
    assert router.used_today("critic") == 1


def test_the_app_asks_the_services_of_the_photo_check():
    with_key = router_from_settings(Settings(_env_file=None, gemini_api_key="x"))
    without = router_from_settings(Settings(_env_file=None))

    assert (with_key.is_set_up(AiTask.CRITIQUE), without.is_set_up(AiTask.CRITIQUE)) == (True, False)


# --- UT-CRIT-004: advice ---------------------------------------------------------------------------------------------


def _findings(**scores):
    opinion = {Criterion(name): Judgement(score, "Too much text.", "অনেক লেখা।") for name, score in scores.items()}
    product = SimpleNamespace(name="Oil", image_path=None)
    context = RuleContext({}, product, SimpleNamespace(name="Shop"), photo_is_stored=False, opinion=opinion)
    return run_rules(context, [one for one in RULES if one.code == AiOpinion.code], (AiOpinion(),))


@pytest.mark.parametrize("criterion", ALL)
@pytest.mark.parametrize(("score", "result"), [(1, ISSUE), (2, ISSUE), (3, VERIFIED), (5, VERIFIED)])
def test_a_low_score_is_advice_and_never_blocks(criterion, score, result):
    (found,) = _findings(**{criterion: score})

    assert (found.rule, found.module, found.result, found.blocking) == ("ai_opinion", "opinion", result, False)
    assert found.severity == ("suggestion" if result == ISSUE else None)
    assert bool(found.suggestion) is (result == ISSUE)
    assert found.code == f"{criterion}_{'low' if result == ISSUE else 'ok'}"
    assert found.values == {"score": score, "note_en": "Too much text.", "note_bn": "অনেক লেখা।"}
    assert f"{score} of 5" in found.message
    assert found.message.endswith("Too much text.")


def test_the_rule_says_nothing_without_an_opinion():
    product = SimpleNamespace(name="Oil", image_path=None)
    assert not AiOpinion().applies(RuleContext({}, product, SimpleNamespace(name="Shop"), photo_is_stored=False))
