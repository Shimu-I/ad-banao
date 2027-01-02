"""An AI paints only light, texture, colour and blur, and a painting with objects is refused (P6-11).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (UT-BG-007 and 008).
"""

import pytest

from app.ai.planner.inputs import BrandVoice
from app.ai.planner.library import MOTIFS, PER_THEME, library_prompt, library_tags, themes
from app.ai.planner.options import options_for
from app.ai.planner.prompt import plan_prompt
from app.ai.playbook.loader import load_playbook
from app.ai.router import AiRouter, AiTask
from app.domain.ai_background import MOODS, build_prompt, names_object
from app.providers.vision import shows_unwanted
from tests.unit.test_backdrops import Looker, _picture, _plan
from tests.unit.test_planner import BRIEF, _reply, _variant
from tests.unit.test_planner import _plan as _planned

# --- UT-BG-007: prompts ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("theme", themes(), ids=lambda one: one.look or one.occasion)
def test_the_library_asks_for_no_object(theme):
    for turn in range(PER_THEME):
        prompt = library_prompt(theme, turn)
        assert not names_object(prompt.split("It is only light")[0])
        assert "without any objects" in prompt
        assert not any(names_object(tag) for tag in library_tags(theme, turn))


def test_the_moods_and_the_plans_of_the_rules_name_no_object():
    plans = [_plan(occasion=occasion) for occasion in (None, "eid", "wedding", "back_to_school")]
    plans.append(_plan(brand=BrandVoice(swatches=("#0f5132", "#fff8e7"))))
    prompts = [variant.background.prompt for plan in plans for variant in plan.variants]

    assert not any(names_object(words) for words in [look for _, look in MOODS.values()] + prompts)
    assert MOTIFS["eid"][0] in prompts[3]


@pytest.mark.parametrize(
    ("prompt", "named"),
    [
        ("Hanging lanterns at dusk", True),
        ("A wooden TABLE, blurred", True),
        ("Shelves and boxes", True),
        ("People on a street", True),
        ("Soft daylight on plaster with fine brush strokes", False),
        ("Forest green and rose gold light, handmade paper texture", False),
        ("Rose petals on silk", True),
        ("Moonlight glow", False),
    ],
)
def test_a_prompt_that_names_an_object_is_known(prompt, named):
    assert names_object(prompt) is named


def test_a_plan_that_wants_an_object_painted_gets_the_usual_prompt():
    def prompt_for(words):
        background = {"source": "generated", "tags": ["calm"], "prompt": words}
        variants = [_variant(background=background), _variant("price_focus"), _variant("badge_corner")]
        return _planned([_reply(*variants)])[0].variants[0].background.prompt

    assert prompt_for("Soft morning light on plaster") == "Soft morning light on plaster"
    replaced = prompt_for("Pencils on a desk in morning light")
    assert not names_object(replaced)
    assert "morning light" not in replaced


def test_the_planner_is_told_to_name_no_object():
    assert "names no object" in plan_prompt(BRIEF, options_for(BRIEF, load_playbook()))


# --- UT-BG-008: refused ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("found", ["text", "objects", "people", "flags", None])
def test_writing_objects_people_and_flags_are_asked_for_in_one_call(found):
    answers = ", ".join(f'"{one}": {str(one == found).lower()}' for one in ("text", "objects", "people", "flags"))
    looker = Looker(f"{{{answers}}}")

    assert shows_unwanted(AiRouter({AiTask.VISION: [looker]}, {}), _picture()) is (found is not None)

    assert len(looker.asked) == 1
    for name in ("text", "objects", "people", "flags", "malformed"):
        assert name in looker.asked[0][0]


@pytest.mark.parametrize(
    "reply",
    [
        '{"text": false, "objects": "perhaps", "people": false, "flags": false}',
        '{"text": false}',
        '{"text": false, "objects": false, "people": false}',
        '{"text": true}',
    ],
)
def test_a_vague_or_incomplete_answer_is_no_answer(reply):
    looker = Looker(reply)

    assert shows_unwanted(AiRouter({AiTask.VISION: [looker]}, {}), _picture()) is None


# --- UT-BG-009: the create page --------------------------------------------------------------------------------------


@pytest.mark.parametrize("mood", list(MOODS))
def test_the_prompt_of_a_mood_is_only_its_light_and_the_rules(mood):
    prompt = build_prompt(mood)

    assert prompt.startswith(MOODS[mood][1])
    assert not names_object(prompt.split("no text")[0])
