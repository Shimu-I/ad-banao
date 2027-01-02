"""scripts/evaluate.py and its 50 briefs: what counts as valid, the times, and a whole run with the stand-in AI (P5-09).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (UT-EVAL-001 to 009).
"""

import csv
import importlib.util
import json
import logging
import sys
from collections import Counter
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import evaluation_checks
import evaluation_rating
import pytest
from PIL import Image

from app.core.config import AiSettings
from app.domain.briefs import brief_problem, checked_draft
from app.domain.catalog import AdSize, GoalId, Language, OccasionId, SegmentId
from app.domain.check_rules import RULES
from app.domain.generation import ProviderError, QuotaReachedError
from app.rendering.scene import SIZES
from app.schemas.briefs import BriefCreate, BriefDraftRequest
from tests.support.fakes import ScriptedProvider

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("evaluate", ROOT / "scripts" / "evaluate.py")
evaluate = importlib.util.module_from_spec(spec)
sys.modules["evaluate"] = evaluate  # dataclasses look their module up
spec.loader.exec_module(evaluate)

GOOD = json.dumps({"description": "A nice bag.", "headline": "Bag", "tagline": "Washable", "cta": "Shop now"})
INVENTED = json.dumps({"description": "Only ৳99 today.", "headline": "Bag", "tagline": "Washable", "cta": "Shop now"})


class _Second(ScriptedProvider):
    name = "second"


def _case(number=2):
    return evaluate.load_cases()[number - 1]


def _copy(*providers):
    return evaluate.write_copy(_case(), evaluate.Services(providers, {})).outcome


# --- the briefs -----------------------------------------------------------------------------------------------------


def test_the_set_has_fifty_briefs_over_all_groups_goals_festivals_and_formats():
    cases = evaluate.load_cases()

    assert len(cases) == len({case.id for case in cases}) == len({case.words for case in cases}) == 50
    briefs = [case.brief for case in cases]
    assert {brief["segment"] for brief in briefs} == set(SegmentId)
    assert {brief["goal"] for brief in briefs} == set(GoalId)
    assert {brief.get("occasion") for brief in briefs} == {None, *OccasionId}
    assert {brief["size"] for brief in briefs} == set(AdSize)
    assert Counter(brief["language"] for brief in briefs) == {Language.EN: 25, Language.BN: 25}


@pytest.mark.parametrize("case", evaluate.load_cases(), ids=lambda case: case.id)
def test_each_brief_fits_the_form_and_its_expected_reading_fits_its_words(case):
    brief = BriefCreate(product_id=1, **case.brief)
    assert BriefDraftRequest(text=case.words).text == case.words
    has_offer = case.product.original_price is not None or brief.offer_text is not None
    assert brief_problem(brief.goal, brief.segment, brief.occasion, has_offer=has_offer) is None

    kept = checked_draft(case.said, case.words).values()
    assert {name: value for name, value in kept.items() if value is not None} == {
        name: Decimal(value) if "price" in name else value for name, value in case.said.items()
    }
    facts = {**case.brief, "price": case.product.price, "original_price": case.product.original_price}
    assert all(str(facts[name]) == value for name, value in case.said.items())


# --- what counts as valid -------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("replies", "outcome"),
    [
        ([GOOD], "first"),
        (["no JSON", GOOD], "repaired"),
        ([INVENTED, GOOD], "repaired"),
        ([INVENTED, INVENTED], "basic"),
        (["no JSON", "no JSON"], "basic"),
        ([INVENTED, "no JSON", GOOD], "later"),
        ([QuotaReachedError("used up")], "no_reply"),
    ],
)
def test_the_outcome_says_how_many_replies_it_took(replies, outcome):
    assert _copy(ScriptedProvider(replies)) == outcome


def test_a_second_service_after_a_bad_one_counts_as_later_but_after_a_silent_one_as_first():
    assert _copy(ScriptedProvider(["no JSON", "no JSON"]), _Second([GOOD])) == "later"
    assert _copy(ScriptedProvider([ProviderError("timeout")]), _Second([GOOD])) == "first"


def test_a_service_with_two_bad_briefs_is_still_asked_for_the_third():
    provider = ScriptedProvider(["no JSON"] * 4 + [GOOD])
    services = evaluate.Services([provider], {})

    outcomes = [evaluate.write_copy(_case(), services).outcome for _ in range(3)]

    assert outcomes == ["basic", "basic", "first"]


def test_the_daily_budget_holds_over_the_whole_run():
    provider = ScriptedProvider([GOOD, GOOD])
    services = evaluate.Services([provider], {"scripted": 1})

    assert [evaluate.write_copy(_case(), services).outcome for _ in range(2)] == ["first", "no_reply"]


def test_the_rate_leaves_out_unanswered_briefs_and_is_unknown_without_answers():
    assert evaluate.valid_rate(["first", "repaired", "later", "basic", "no_reply"]) == 0.5
    assert evaluate.valid_rate(["no_reply"]) is None
    assert evaluate.valid_rate([]) is None


# --- reading the words ----------------------------------------------------------------------------------------------


def test_a_reading_is_compared_field_by_field():
    said = {"goal": "offer", "price": "400", "offer_text": "20% off"}
    found = {"goal": GoalId.OFFER, "price": Decimal("400.00"), "offer_text": "20% OFF everything", "size": AdSize.FB}

    assert evaluate.compare(said, found) == evaluate.Reading(right=3, missed=[], wrong=["size"])
    assert evaluate.compare(said, {"price": Decimal(40)}) == evaluate.Reading(0, ["goal", "offer_text"], ["price"])
    assert evaluate.compare({}, {"language": Language.BN}) == evaluate.Reading(0, [], [])


# --- times and verdicts ---------------------------------------------------------------------------------------------


def test_the_95th_percentile_is_a_measured_time():
    assert evaluate.percentile([float(n) for n in range(1, 101)], 95) == 95.0
    assert evaluate.percentile([3.0, 1.0], 50) == 1.0
    assert evaluate.percentile([], 95) is None


@pytest.mark.parametrize(
    ("value", "real", "verdict"),
    [(0.95, True, "met"), (0.94, True, "not met"), (None, True, "cannot say"), (1.0, False, "cannot say")],
)
def test_a_target_is_never_met_by_the_stand_in_or_without_a_number(value, real, verdict):
    assert evaluate.verdict(value, lambda rate: rate >= evaluate.VALID_TARGET, real=real) == verdict


# --- a whole run ----------------------------------------------------------------------------------------------------


def test_a_run_over_all_briefs_with_the_stand_in_draws_every_ad(tmp_path):
    level = logging.getLogger("app").level

    assert evaluate.main(["--out", str(tmp_path)]) == 0
    assert logging.getLogger("app").level == level  # quiet only while it runs

    results = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert len(results["briefs"]) == 50
    for brief in results["briefs"]:
        assert [step["name"] for step in brief["steps"]] == ["rules", "draft", "copy", "plan", "render"]
        assert all(step["seconds"] >= 0 for step in brief["steps"])
        assert brief["steps"][4]["outcome"] == "ok", brief
        assert len(brief["steps"][3]["design"]["variants"]) == 3
    assert {brief["steps"][n]["outcome"] for brief in results["briefs"] for n in (2, 3)} == {"first"}
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "50 of 50 briefs" in summary
    assert "stand-in" in summary
    assert "cannot say" in summary
    assert "| met |" not in summary


def test_a_picture_that_cannot_be_drawn_fails_the_run(tmp_path, monkeypatch):
    monkeypatch.setattr(evaluate, "product_photo", lambda: b"no picture")

    assert evaluate.main(["--out", str(tmp_path), "--limit", "1"]) == 1

    step = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))["briefs"][0]["steps"][4]
    assert step["outcome"] == "failed"
    assert "photo" in step["problem"]


def test_only_the_ai_steps_asked_for_run(tmp_path):
    assert evaluate.main(["--out", str(tmp_path), "--limit", "1", "--ask", "plan"]) == 0
    assert evaluate.main(["--out", str(tmp_path / "draft"), "--limit", "1", "--ask", "draft"]) == 0

    names = [
        [
            step["name"]
            for step in json.loads((folder / "results.json").read_text(encoding="utf-8"))["briefs"][0]["steps"]
        ]
        for folder in (tmp_path, tmp_path / "draft")
    ]
    assert names == [["rules", "plan", "render"], ["rules", "draft"]]


def test_the_reason_for_a_repair_is_in_the_report():
    services = evaluate.Services([ScriptedProvider(["no JSON", "no JSON"])], {})

    plan = evaluate.make_design(_case(), services)

    assert (plan.outcome, plan.source) == ("basic", "basic")
    assert "JSON" in plan.problem


def test_what_was_measured_is_kept_when_the_run_is_stopped(tmp_path, monkeypatch):
    whole, seen = evaluate.run_case, []

    def stop_at_the_second(*args):
        if seen:
            raise KeyboardInterrupt
        seen.append(1)
        return whole(*args)

    monkeypatch.setattr(evaluate, "run_case", stop_at_the_second)
    with pytest.raises(KeyboardInterrupt):
        evaluate.main(["--out", str(tmp_path)])

    assert "1 of 50 briefs" in (tmp_path / "summary.md").read_text(encoding="utf-8")


def test_a_real_run_without_keys_is_refused_and_writes_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        evaluate, "real_settings", lambda: AiSettings(_env_file=None, gemini_api_key="", groq_api_key="")
    )

    assert evaluate.main(["--real", "--out", str(tmp_path / "new")]) == 2
    assert "no AI service has a key" in capsys.readouterr().err
    assert not (tmp_path / "new").exists()


# --- checks and repairs (P6-10) ---------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def checked():
    """The checks of two briefs: one with a discount in English, one in Bangla."""
    cases = [_case(1), next(case for case in evaluate.load_cases() if case.brief["language"] == "bn")]
    services = evaluate.Services(evaluate.providers_from_settings(AiSettings(_env_file=None, fake=True)), {})
    return [evaluate.run_case(case, services, "forest", ["plan"]).checks for case in cases]


def test_every_error_that_is_put_in_is_found_and_stops_the_approval(checked):
    kinds = {error.name for error in evaluation_checks.ERRORS}
    broken = [one for checks in checked for one in checks if one.error]

    assert {one.error for one in broken} == kinds
    assert all(one.found and not one.approvable for one in broken), broken
    blocking = {rule.code for rule in RULES if rule.blocking}
    assert {error.rule for error in evaluation_checks.ERRORS} == blocking


def test_an_error_with_a_repair_is_repaired_and_the_others_stay(checked):
    with_repair = {error.name for error in evaluation_checks.ERRORS if error.has_repair}
    broken = [one for checks in checked for one in checks if one.error]

    for one in broken:
        if one.error in with_repair:
            assert one.repaired == one.stops, one
            assert one.approvable_after
    assert any(not one.approvable_after for one in broken if one.error not in with_repair)


def test_the_ads_as_they_were_made_are_checked_first_and_can_be_approved(checked):
    for checks in checked:
        made = [one for one in checks if not one.error]
        assert checks[:3] == made
        assert [(one.variant, one.found, one.approvable) for one in made] == [(n, None, True) for n in range(3)]


def _check(error="", stops=(), repaired=(), *, found=None, after=False):
    return evaluation_checks.AdCheck(0, error, found, list(stops), list(repaired), [], [], not stops, after)


def test_the_repair_rate_counts_problems_and_is_unknown_without_any():
    price, over = "price lowered after the ad was made", "offer is over"
    checks = [_check(), _check(price, ["a", "b"], ["a", "b"]), _check(over, ["c", "d"], [])]

    assert evaluation_checks.repair_rate(checks) == 0.5
    assert evaluation_checks.repair_rate(evaluation_checks.repairable(checks)) == 1.0
    assert evaluation_checks.repair_rate([_check()]) is None


def test_the_summary_has_the_blocking_rate():
    checks = [_check(), _check(stops=["a"], repaired=["a"], after=True), _check("offer is over", ["c"], found=True)]

    text = "\n".join(evaluation_checks.summary_of_checks(checks))

    assert "| cannot be approved (blocking rate) | 1 | 50.0% |" in text
    assert "| a | stops the approval | 1 | 1 |" in text
    assert "| offer is over (no repair) | 1 | 1 | 1 | 0 | 0 |" in text


def test_an_error_that_no_rule_finds_fails_the_run(tmp_path, monkeypatch):
    monkeypatch.setattr(evaluate, "check_plan", lambda *_: [_check("offer is over", found=False)])

    assert evaluate.main(["--out", str(tmp_path), "--limit", "1", "--ask", "plan"]) == 1


def test_a_repair_gets_words_from_the_facts_of_that_moment():
    case, provider = _case(), ScriptedProvider([GOOD, GOOD])
    write = evaluate._words_for_repairs(case, evaluate.Services([provider], {}), [])
    cheaper = replace(case.product, price=Decimal("123"))

    for product in (case.product, case.product, cheaper, cheaper):
        write(product, case.brand)

    assert len(provider.prompts) == 2
    assert "123" in provider.prompts[1]


def test_the_plans_of_an_earlier_run_are_used_again_without_an_ai(tmp_path, monkeypatch):
    monkeypatch.setattr(evaluate, "REPORTS", tmp_path)
    assert evaluate.main(["--out", str(tmp_path / "one"), "--limit", "2", "--ask", "plan"]) == 0
    earlier = tmp_path / "one" / "results.json"

    assert evaluate.main(["--out", str(tmp_path / "two"), "--plans", str(earlier), "--jobs", "2"]) == 0

    one, two = (json.loads((tmp_path / name / "results.json").read_text(encoding="utf-8")) for name in ("one", "two"))
    assert [brief["id"] for brief in two["briefs"]] == ["brief-01", "brief-02"]
    for before, after in zip(one["briefs"], two["briefs"], strict=True):
        assert after["steps"][1] == before["steps"][1]
        assert len(after["checks"]) == len(before["checks"])
    assert two["real"] is False


def test_plans_are_read_only_from_the_folder_of_the_reports(tmp_path, monkeypatch, capsys):
    (tmp_path / "reports").mkdir()
    monkeypatch.setattr(evaluate, "REPORTS", tmp_path / "reports")
    outside = tmp_path / "results.json"
    outside.write_text(json.dumps({"real": True, "services": [], "briefs": []}), encoding="utf-8")

    for asked in (outside, tmp_path / "reports" / ".." / "results.json", tmp_path / "reports" / "missing.json"):
        assert evaluate.main(["--plans", str(asked), "--out", str(tmp_path / "new")]) == 2
        assert "earlier run under" in capsys.readouterr().err
    assert not (tmp_path / "new").exists()


def test_an_earlier_run_without_plans_is_refused(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(evaluate, "REPORTS", tmp_path)
    earlier = tmp_path / "results.json"
    earlier.write_text(json.dumps({"real": True, "services": [], "briefs": []}), encoding="utf-8")

    assert evaluate.main(["--plans", str(earlier), "--out", str(tmp_path / "new")]) == 2
    assert "no plans" in capsys.readouterr().err
    assert not (tmp_path / "new").exists()


# --- the sheets for raters (P6-10) ------------------------------------------------------------------------------------


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.reader(file))


def test_raters_get_numbered_pictures_and_do_not_see_how_they_were_made(tmp_path):
    assert evaluate.main(["--out", str(tmp_path), "--limit", "4", "--ask", "plan", "--raters", "5"]) == 0

    folder, words = tmp_path / "rating", {case.words: case.id for case in evaluate.load_cases()}
    key = {row[0]: dict(zip(_rows(folder / "key.csv")[0], row, strict=True)) for row in _rows(folder / "key.csv")[1:]}
    assert sorted(path.name for path in (folder / "pictures").iterdir()) == sorted(key)
    sheets = [_rows(folder / f"rater-{number:02}.csv") for number in range(1, 6)]
    for header, *rows in sheets:
        assert header[2:] == list(evaluation_rating.QUESTIONS)
        assert {row[0]: words[row[1]] for row in rows} == {name: one["brief"] for name, one in key.items()}
        assert all(not any(row[2:]) for row in rows)
        assert "fake" not in str(rows)
    assert len({tuple(row[0] for row in sheet) for sheet in sheets}) > 1  # not all in one order
    for name, one in key.items():
        with Image.open(folder / "pictures" / name) as picture:
            assert picture.size == SIZES[one["size"]][:2]
            assert not picture.info  # nothing in the file tells where it comes from


def test_a_new_set_of_sheets_replaces_the_old_one_and_nothing_else(tmp_path):
    args = ["--out", str(tmp_path), "--ask", "plan"]
    assert evaluate.main([*args, "--limit", "2", "--raters", "2"]) == 0
    (tmp_path / "rating" / "notes.txt").write_text("mine", encoding="utf-8")
    first = (tmp_path / "rating" / "rater-01.csv").read_bytes()
    assert evaluate.main([*args, "--limit", "2", "--raters", "1"]) == 0

    names = sorted(path.name for path in (tmp_path / "rating").iterdir())
    assert names == ["key.csv", "notes.txt", "pictures", "rater-01.csv"]
    assert (tmp_path / "rating" / "rater-01.csv").read_bytes() == first
