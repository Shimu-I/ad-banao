"""What the library of backgrounds should hold, and how a painted picture is judged (P5-14).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (UT-LIB-001 to 003).
"""

import io

import pytest
from PIL import Image

from app.ai.planner.library import MOTIFS, PER_THEME, library_prompt, library_tags, themes
from app.ai.playbook.loader import load_playbook
from app.domain.backdrops import ColourFamily, alike, is_as_asked
from app.rendering.picture_facts import picture_facts
from tests.support.paintings import painting

PLAYBOOK = load_playbook()
WARM, GREEN, COOL = ColourFamily.WARM, ColourFamily.GREEN, ColourFamily.COOL


def _flat(colour, size=(64, 64)):
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, "PNG")
    return out.getvalue()


# --- UT-LIB-001: themes and prompts ----------------------------------------------------------------------------------


def test_the_painter_is_told_the_tone_and_the_right_red():
    prompts = {one.look or one.occasion: library_prompt(one, 0) for one in themes()}

    assert "Colours: crimson" in prompts["wedding"]
    assert "Deep and dark" in prompts["wedding"]
    assert "Bright and light" in prompts["natural"]


def test_there_is_a_theme_for_every_look_and_every_occasion():
    found = [(one.look, one.occasion) for one in themes()]

    assert found == [(look.id, None) for look in PLAYBOOK.looks] + [(None, day.id) for day in PLAYBOOK.occasions]
    assert set(MOTIFS) == {one for pair in found for one in pair if one}


@pytest.mark.parametrize("theme", themes(), ids=lambda one: one.look or one.occasion)
def test_a_theme_has_a_different_prompt_for_each_of_its_pictures(theme):
    prompts = [library_prompt(theme, turn) for turn in range(PER_THEME)]

    assert len(set(prompts)) == PER_THEME
    for prompt in prompts:
        assert "empty surface" in prompt
        assert "no text" in prompt
        assert "no products" in prompt
        assert "#" not in prompt
        assert not any(sign.isdigit() for sign in prompt)
    assert library_prompt(theme, PER_THEME) == prompts[0]


@pytest.mark.parametrize("theme", themes(), ids=lambda one: one.look or one.occasion)
def test_tags_are_single_words_in_small_letters(theme):
    tags = library_tags(theme, 1)

    assert tags
    assert all(tag == tag.lower() and " " not in tag for tag in tags)
    assert theme.families


# --- UT-LIB-002: tone and colours ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("colour", "dark", "family"),
    [
        ("#0f5132", True, GREEN),
        ("#c8102e", True, WARM),
        ("#1d4e89", True, COOL),
        ("#ffd400", False, WARM),
        ("#f7f7f5", False, None),
        ("#14110f", True, None),
        ("#999999", None, None),
    ],
)
def test_the_tone_and_the_colours_of_a_picture(colour, dark, family):
    facts = picture_facts(_flat(colour))

    assert facts.dark is dark
    assert facts.strong_families == ({family} if family else set())


def test_a_picture_must_have_the_tone_and_no_strong_colour_nobody_asked_for():
    green = picture_facts(_flat("#0f5132"))

    assert is_as_asked(green, dark=True, families={GREEN, WARM})
    assert not is_as_asked(green, dark=False, families={GREEN, WARM})
    assert not is_as_asked(green, dark=True, families={WARM})
    assert is_as_asked(picture_facts(_flat("#14110f")), dark=True, families={WARM})
    assert not is_as_asked(picture_facts(_flat("#999999")), dark=True, families={WARM})


# --- UT-LIB-003: the same picture ------------------------------------------------------------------------------------


def test_a_smaller_or_harder_pressed_copy_is_the_same_picture():
    data = painting("Colours: green.", 1)
    out = io.BytesIO()
    with Image.open(io.BytesIO(data)) as picture:
        picture.resize((300, 300)).save(out, "JPEG", quality=60)

    assert alike(picture_facts(data).fingerprint, picture_facts(out.getvalue()).fingerprint)


def test_other_shapes_are_another_picture():
    prints = [picture_facts(painting("Colours: green.", number)).fingerprint for number in range(100)]

    assert not any(alike(one, other) for at, one in enumerate(prints) for other in prints[:at])
    assert all(len(one) == 32 for one in prints)
