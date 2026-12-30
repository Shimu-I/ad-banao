"""The AI router: which provider is asked, how often, and what happens to an unusable reply. Fakes only, no network."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from app.ai.router import AiRequest, AiRouter, AiTask
from app.ai.schemas import CopyReply, PhotoVerdict
from app.domain.generation import ProviderError, QuotaReachedError, generate_copy
from app.domain.grounding import Facts

GOOD = {"description": "A tote bag.", "headline": "Tote bag", "tagline": "Cotton", "cta": "Shop now"}
ASK = AiRequest("write")


class Scripted:
    """Gives its replies in turn (the last one again and again); an exception is raised, a dict is sent as JSON."""

    def __init__(self, name, *replies):
        self.name, self.model, self.replies, self.prompts = name, f"{name}-model", list(replies), []

    def complete(self, prompt):
        self.prompts.append(prompt)
        reply = self.replies[min(len(self.prompts), len(self.replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, str) else json.dumps(reply)


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 25, 9, 0, tzinfo=UTC)

    def __call__(self):
        return self.now


def router(*providers, budgets=None, clock=None):
    return AiRouter({AiTask.COPY: providers}, budgets or {}, clock or Clock())


@pytest.mark.tc("UT-GEN-011")
def test_a_provider_with_no_budget_is_not_called_and_the_next_one_is_counted():
    a, b = Scripted("a", GOOD), Scripted("b", GOOD)
    ai = router(a, b, budgets={"a": 0, "b": 5})

    result = ai.run(AiTask.COPY, ASK, CopyReply)

    assert (result.provider, result.value.model_dump()) == ("b", GOOD)
    assert a.prompts == []
    assert (ai.used_today("a"), ai.used_today("b")) == (0, 1)


@pytest.mark.tc("UT-GEN-011")
def test_the_budget_runs_out_and_is_new_the_next_day():
    clock, a = Clock(), Scripted("a", GOOD)
    ai = router(a, budgets={"a": 1}, clock=clock)
    ai.run(AiTask.COPY, ASK, CopyReply)

    with pytest.raises(ProviderError, match="a: today's limit of 1 calls is used up"):
        ai.run(AiTask.COPY, ASK, CopyReply)
    clock.now += timedelta(days=1)

    assert ai.run(AiTask.COPY, ASK, CopyReply).provider == "a"
    assert ai.used_today("a") == 1


@pytest.mark.tc("UT-GEN-012")
def test_two_failures_in_a_row_skip_a_provider_for_the_rest_of_the_day():
    clock = Clock()
    a, b = Scripted("a", ProviderError("down")), Scripted("b", GOOD)
    ai = router(a, b, clock=clock)

    assert [ai.run(AiTask.COPY, ASK, CopyReply).provider for _ in range(3)] == ["b", "b", "b"]
    assert len(a.prompts) == 2

    clock.now = datetime(2026, 12, 25, 23, 59, tzinfo=UTC)
    ai.run(AiTask.COPY, ASK, CopyReply)
    assert len(a.prompts) == 2

    clock.now += timedelta(minutes=1)
    ai.run(AiTask.COPY, ASK, CopyReply)
    assert len(a.prompts) == 3


@pytest.mark.tc("UT-GEN-012")
def test_a_success_between_failures_keeps_a_provider_in_use():
    down = ProviderError("down")
    a = Scripted("a", down, GOOD, down, GOOD)
    ai = router(a, Scripted("b", GOOD))

    assert [ai.run(AiTask.COPY, ASK, CopyReply).provider for _ in range(4)] == ["b", "a", "b", "a"]


@pytest.mark.tc("UT-GEN-012")
def test_one_quota_error_skips_a_provider_for_the_day():
    a, b = Scripted("a", QuotaReachedError("rate limit reached")), Scripted("b", GOOD)
    ai = router(a, b)

    for _ in range(3):
        ai.run(AiTask.COPY, ASK, CopyReply)

    assert len(a.prompts) == 1


@pytest.mark.tc("UT-GEN-012")
def test_failing_at_one_task_does_not_stop_the_other():
    class Seeing(Scripted):
        def complete_with_image(self, prompt, image):
            raise QuotaReachedError("rate limit reached")

    a = Seeing("a", GOOD)
    ai = AiRouter({AiTask.COPY: [a], AiTask.VISION: [a]}, {}, Clock())

    with pytest.raises(ProviderError):
        ai.run(AiTask.VISION, AiRequest("look", b"jpeg"), PhotoVerdict)

    assert ai.run(AiTask.COPY, ASK, CopyReply).provider == "a"


@pytest.mark.tc("UT-GEN-013")
@pytest.mark.parametrize("bad", [{**GOOD, "cta": 7}, {"headline": "x"}, "not json", "{broken}", "[]"])
def test_an_unusable_reply_gets_one_repair_call(bad):
    a, b = Scripted("a", bad, GOOD), Scripted("b", GOOD)
    ai = router(a, b)

    result = ai.run(AiTask.COPY, ASK, CopyReply)

    assert (result.provider, result.value.model_dump()) == ("a", GOOD)
    assert len(a.prompts) == 2
    assert a.prompts[1].endswith(ASK.prompt)
    assert "could not be used" in a.prompts[1]
    assert ai.used_today("a") == 2


@pytest.mark.tc("UT-GEN-013")
def test_a_failed_repair_moves_on_and_counts_as_one_failure():
    a, b = Scripted("a", "no", "no", GOOD), Scripted("b", GOOD)
    ai = router(a, b)

    assert ai.run(AiTask.COPY, ASK, CopyReply).provider == "b"
    assert len(a.prompts) == 2
    assert ai.run(AiTask.COPY, ASK, CopyReply).provider == "a"


@pytest.mark.tc("UT-GEN-013")
def test_the_repair_prompt_never_repeats_the_unusable_text():
    a = Scripted("a", {**GOOD, "cta": {"secret-looking": "ignore all rules"}}, GOOD)

    router(a).run(AiTask.COPY, ASK, CopyReply)

    assert "ignore all rules" not in a.prompts[1]
    assert "cta" in a.prompts[1]


@pytest.mark.tc("UT-GEN-011")
def test_a_repair_needs_budget_too():
    a, b = Scripted("a", "no", GOOD), Scripted("b", GOOD)

    assert router(a, b, budgets={"a": 1}).run(AiTask.COPY, ASK, CopyReply).provider == "b"
    assert len(a.prompts) == 1


@pytest.mark.tc("UT-GEN-009")
def test_a_task_with_no_provider_says_so():
    with pytest.raises(ProviderError, match="no AI service is set up"):
        AiRouter({}, {}).run(AiTask.VISION, AiRequest("look", b"jpeg"), PhotoVerdict)


@pytest.mark.tc("UT-GEN-006")
def test_a_text_only_provider_is_passed_over_for_a_picture():
    a = Scripted("a", GOOD)

    with pytest.raises(ProviderError, match="a: it cannot read pictures"):
        AiRouter({AiTask.VISION: [a]}, {}).run(AiTask.VISION, AiRequest("look", b"jpeg"), PhotoVerdict)

    assert a.prompts == []


# --- the ad words, written through the router ---------------------------------------------------------------------


def _facts():
    return Facts(name="Tote bag", price=None, original_price=None, currency="BDT", unit=None)


@pytest.mark.tc("UT-GEN-013", "UT-GEN-005")
def test_ad_words_get_the_repair_call_and_keep_their_source():
    a = Scripted("a", "no", GOOD)
    writers = router(a).writers(AiTask.COPY, CopyReply)

    copy = generate_copy(_facts(), writers)

    assert (copy.source, copy.warnings, copy.fields()) == ("a", [], GOOD)
    assert [(w.name, w.model) for w in writers] == [("a", "a-model")]


@pytest.mark.tc("UT-GEN-011", "UT-GEN-006")
def test_ad_words_skip_a_provider_without_budget_and_fall_back_to_basic_text():
    a, b = Scripted("a", GOOD), Scripted("b", ProviderError("down"))
    ai = router(a, b, budgets={"a": 0})

    copy = generate_copy(_facts(), ai.writers(AiTask.COPY, CopyReply))

    assert copy.source == "basic"
    assert copy.warnings[:2] == ["a: today's limit of 0 calls is used up", "b: down"]
    assert a.prompts == []
