"""What the checks, the render spec and a plan know about the badge, the contact and the reading level (P5-15).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (UT-VER-020, UT-RND-029, UT-RND-030, UT-PLAN-012).
"""

from dataclasses import replace

from app.ai.planner.inputs import Buyers
from app.ai.planner.plan import make_plan
from app.ai.planner.scene import variant_scene
from app.ai.planner.spec import DesignSpec
from app.ai.playbook.loader import load_playbook
from app.ai.playbook.model import PICTURE_SLOTS, Align, Slot
from app.ai.router import AiRouter
from app.domain.catalog import ReadingLevel
from app.domain.check_rules import RULESET_VERSION
from app.domain.grounding import facts_from_product
from app.rendering.compositor import compose
from app.services.render_spec import build_spec
from app.verification.ads import verify_ad
from tests.unit.test_designed_ads import BRAND, PRODUCT
from tests.unit.test_designed_ads import _scene as designed_scene
from tests.unit.test_planner import BRIEF


def _scene(**changes):
    brief = replace(BRIEF, facts=facts_from_product(PRODUCT, BRAND))
    plan = make_plan(AiRouter({}, {}), brief)[0]
    return variant_scene(plan, 0, PRODUCT, BRAND, copy_source="basic") | changes


def _issues(scene, **options):
    outcomes = verify_ad(scene, PRODUCT, BRAND, photo_is_stored=True, **options)
    return {(one.module, one.evidence.get("field")) for one in outcomes if one.result == "issue_found"}


def test_the_badge_and_the_contact_are_checked_like_the_headline():
    assert _issues(_scene()) == set()
    assert ("claims", "badge") in _issues(_scene(badge="91% off"))
    assert ("claims", "badge") in _issues(_scene(badge="Guaranteed"))
    assert ("claims", "contact") in _issues(_scene(contact="WhatsApp +8801999888777"))
    assert ("brand", None) in _issues(_scene(contact="Another page"))
    assert RULESET_VERSION == 4


def test_the_offer_of_the_brief_supports_a_number():
    scene = _scene(tagline="Buy 41, pay for 40")
    assert ("claims", "tagline") in _issues(scene)
    assert _issues(scene | {"offer": "Buy 41, pay for 40"}) == set()


def test_the_render_spec_lists_every_arrangement_with_its_places():
    playbook = load_playbook()
    listed = build_spec().arrangements

    assert [(one.key, one.playbook_version) for one in listed] == [
        (one.id, playbook.version) for one in playbook.archetypes
    ]
    for one, archetype in zip(listed, playbook.archetypes, strict=True):
        assert one.centred is (archetype.align == Align.CENTER)
        for size, slots in archetype.layouts.items():
            places = one.layouts[size]
            assert set(places) == {slot.value for slot in slots}
            for slot, box in slots.items():
                place = places[slot.value]
                assert (place.x, place.y, place.w, place.h) == (box.x, box.y, box.w, box.h)
                assert place.fs == (None if slot in PICTURE_SLOTS else box.font_size)


def test_bigger_letters_get_a_higher_place():
    words = "Cold pressed mustard oil from Bogura"

    def size(**headline):
        page = compose(designed_scene("split_screen", headline=words, layout={"headline": headline}))
        return page.words[Slot.HEADLINE].lines[0].font.size

    [place] = [one.layouts["fb"][Slot.HEADLINE] for one in load_playbook().archetypes if one.id == "split_screen"]
    assert size(fs=place.font_size * 1.5, w=place.w * 1.5) > size() * 1.3


def test_an_own_audience_gets_the_number_of_texts_it_can_read():
    levels = load_playbook().copy_rules.reading_levels

    def texts(level):
        plan = make_plan(AiRouter({}, {}), replace(BRIEF, buyers=Buyers(reading_level=level)))[0]
        slots = variant_scene(plan, 0, PRODUCT, BRAND, copy_source="basic")["design"]["slots"]
        assert plan.reading_level == level
        return len(set(slots) - {"photo", "logo"})

    counts = [texts(level) for level in ReadingLevel]

    assert all(count <= levels[level].text_pieces for count, level in zip(counts, ReadingLevel, strict=True))
    assert min(counts) < max(counts)


def test_a_plan_from_before_the_level_was_stored_still_reads():
    plan = make_plan(AiRouter({}, {}), BRIEF)[0]
    old = plan.model_dump(mode="json")
    del old["reading_level"]

    assert DesignSpec.model_validate(old).reading_level is None
    assert variant_scene(DesignSpec.model_validate(old), 0, PRODUCT, BRAND, copy_source="basic")["design"]["slots"]
