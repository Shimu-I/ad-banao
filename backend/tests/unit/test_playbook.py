"""The playbook (P5-04): the file fits its schema, each name in it leads somewhere, and old versions never change."""

import copy
import hashlib
import json
from itertools import combinations
from pathlib import Path

import jsonschema
import pytest
from fastapi.testclient import TestClient

from app import factory
from app.ai.playbook import loader
from app.ai.playbook.loader import PLAYBOOK_VERSION, PlaybookError, load_playbook, parse_playbook, schema_text
from app.ai.playbook.model import Slot
from app.core.config import Settings
from app.domain.catalog import AdSize, BrandTrait
from app.domain.generation import MAX_LENGTHS
from app.domain.grounding import Facts, check_generated_text
from app.rendering.scene import SIZES
from tests.support.plugin import make_app

FOLDER = Path(loader.__file__).parent
RECORD = Path(__file__).resolve().parents[1] / "goldens" / "versions.json"
CURRENT = FOLDER / f"v{PLAYBOOK_VERSION}.json"
NO_FACTS = Facts(name="Mustard Oil", price=None, original_price=None, currency="BDT", unit=None)


@pytest.fixture
def data():
    return json.loads(CURRENT.read_text(encoding="utf-8"))


def by_id(entries):
    return {entry["id"]: entry for entry in entries}


def test_every_version_fits_the_json_schema():
    schema = json.loads((FOLDER / "schema.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)

    for path in FOLDER.glob("v*.json"):
        jsonschema.Draft202012Validator(schema).validate(json.loads(path.read_text(encoding="utf-8")))


def test_the_schema_file_is_the_one_of_the_models():
    assert (FOLDER / "schema.json").read_text(encoding="utf-8") == schema_text(), (
        "write it again, from backend/: python -m app.ai.playbook.loader"
    )


def test_a_version_never_changes_once_it_is_recorded():
    record = json.loads(RECORD.read_text(encoding="utf-8"))["PLAYBOOK_VERSION"]
    files = {
        path.stem.removeprefix("v"): hashlib.sha256(
            json.dumps(json.loads(path.read_text(encoding="utf-8")), sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        for path in FOLDER.glob("v*.json")
    }

    assert files == record, "a changed playbook is a new file, v<n+1>.json; add its line to versions.json"
    assert max(map(int, files)) == PLAYBOOK_VERSION


def test_it_has_the_content_of_the_plan():
    playbook = load_playbook()

    assert len(playbook.segments) == 7
    assert [goal.id for goal in playbook.goals] == ["sell_now", "offer", "launch", "awareness", "messages", "restock"]
    assert len(playbook.archetypes) == 8
    assert len(playbook.type_pairs) == 6
    assert all(set(archetype.layouts) == set(AdSize) for archetype in playbook.archetypes)
    assert {trait for pair in playbook.type_pairs for trait in pair.traits} == set(BrandTrait)
    assert (playbook.palette_rules.body_contrast, playbook.palette_rules.large_contrast) == (4.5, 3.0)


def test_every_goal_leaves_a_choice_of_three_archetypes_that_suit_it():
    playbook = load_playbook()

    for goal in playbook.goals:
        assert sum(goal.id in archetype.goals for archetype in playbook.archetypes) >= 3, goal.id


def test_the_words_pass_our_own_checks_without_any_facts():
    playbook = load_playbook()

    for goal in playbook.goals:
        for words in goal.cta:
            texts = {"cta": words.en, "tagline": words.bn}
            assert check_generated_text(texts, NO_FACTS) == []
    lengths = playbook.copy_rules.max_characters
    assert {name: lengths[name] for name in MAX_LENGTHS} == MAX_LENGTHS


def test_no_two_pieces_of_a_layout_cover_each_other():
    for archetype in load_playbook().archetypes:
        for size, layout in archetype.layouts.items():
            for (one, a), (two, b) in combinations(layout.items(), 2):
                apart = a.x + a.w <= b.x or b.x + b.w <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y
                assert apart, (archetype.id, size, one, two)


def test_every_text_has_room_for_a_line_and_the_photo_is_large():
    for archetype in load_playbook().archetypes:
        for size, layout in archetype.layouts.items():
            width, height, _ = SIZES[size]
            photo = layout[Slot.PHOTO]
            assert photo.w * photo.h >= 2500, (archetype.id, size)  # a quarter of the picture, as P6-08 asks
            for slot, box in layout.items():
                if box.font_size is not None:
                    assert box.h >= box.font_size * 1.2 * width / height, (archetype.id, size, slot)


def segment(data):
    return data["segments"][0]


def layout(data):
    return data["archetypes"][0]["layouts"]["fb"]


BROKEN = {
    "unknown archetype": (lambda d: segment(d).update(archetypes=["nowhere"]), "nowhere"),
    "unknown look": (lambda d: segment(d).update(looks=["nowhere"]), "nowhere"),
    "unknown reading level": (lambda d: segment(d).update(reading_level="nowhere"), "reading_level"),
    "unknown goal": (lambda d: d["archetypes"][0].update(goals=["nowhere"]), "nowhere"),
    "unknown type pair": (lambda d: d["looks"][0].update(type_pairs=["nowhere"]), "nowhere"),
    "unknown default": (lambda d: d["defaults"].update(segment="nowhere"), "nowhere"),
    "unknown font": (lambda d: d["type_pairs"][0]["headline"].update(bangla="comic-sans"), "comic-sans"),
    "font without Bangla": (lambda d: d["type_pairs"][0]["body"].update(bangla="dm-sans"), "dm-sans"),
    "weight without a file": (lambda d: d["type_pairs"][0]["body"].update(weight=600), "600"),
    "same id twice": (lambda d: d["goals"][1].update(id=d["goals"][0]["id"]), "twice"),
    "archetype without a size": (lambda d: d["archetypes"][0]["layouts"].pop("story"), "story"),
    "layout without a slot": (lambda d: layout(d).pop("price"), "price"),
    "text without a font size": (lambda d: layout(d)["headline"].pop("font_size"), "headline"),
    "outside the picture": (lambda d: layout(d)["photo"].update(x=90), "photo"),
    "outside the safe zone": (lambda d: layout(d)["headline"].update(x=0), "headline"),
    "button text too long": (lambda d: d["goals"][0]["cta"][0].update(en="x" * 26), "26"),
    "optional but not shown": (lambda d: d["goals"][0].update(optional=["badge"]), "badge"),
    "ages upside down": (lambda d: segment(d).update(age_min=60, age_max=20), "age"),
    "too much text for easy reading": (lambda d: d["goals"][1].update(optional=[]), "offer"),
    "not a colour": (lambda d: d["occasions"][0].update(swatches=["green"]), "swatches"),
    "unknown field": (lambda d: d.update(extra=1), "extra"),
}


@pytest.mark.parametrize("case", BROKEN)
def test_a_broken_playbook_is_refused_and_the_message_names_the_mistake(data, case):
    change, named = BROKEN[case]
    broken = copy.deepcopy(data)
    change(broken)

    with pytest.raises(PlaybookError, match=named):
        parse_playbook(json.dumps(broken), PLAYBOOK_VERSION)


def test_the_number_in_the_file_is_the_one_in_its_name(data):
    with pytest.raises(PlaybookError, match="version"):
        parse_playbook(json.dumps(data), PLAYBOOK_VERSION + 1)


def test_an_unknown_version_is_refused():
    with pytest.raises(PlaybookError, match="999"):
        load_playbook(999)


def test_it_is_read_once():
    assert load_playbook() is load_playbook(PLAYBOOK_VERSION)


def test_the_app_does_not_start_with_a_broken_playbook(monkeypatch):
    def broken():
        raise PlaybookError("broken")

    monkeypatch.setattr(factory, "load_playbook", broken)

    with pytest.raises(PlaybookError, match="broken"), TestClient(make_app(Settings(_env_file=None))):
        pass
