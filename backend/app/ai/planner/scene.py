"""Turns a planned variant into the scene of an ad: plain data that app.rendering.drawing can draw at any time."""

from typing import Any

from app.ai.planner.spec import DesignSpec
from app.ai.playbook.loader import load_playbook
from app.ai.playbook.model import PICTURE_SLOTS, Goal, Slot
from app.domain.ads import build_scene
from app.domain.catalog import Language, Template
from app.domain.records import BrandRecord, ProductRecord


def variant_scene(
    plan: DesignSpec, number: int, product: ProductRecord, brand: BrandRecord, *, copy_source: str
) -> dict[str, Any]:
    """Everything needed to draw one variant of a plan, with the words in the plan's language.

    Args:
        plan: The plan.
        number: Which variant, from 0.
        product: Its price, unit and photo.
        brand: Its name, logo and contact.
        copy_source: Who wrote the words.

    Raises:
        SceneError: The product has no price.
    """
    playbook = load_playbook(plan.playbook_version)
    goal = next(one for one in playbook.goals if one.id == plan.goal)
    segment = next(one for one in playbook.segments if one.id == plan.segment)
    variant = plan.variants[number]
    copy = variant.copy_bn if plan.language == Language.BN else variant.copy_en
    scene = build_scene(
        product,
        brand,
        size=plan.size,
        template=Template.FOREST,  # not used by a design; every scene names one
        background=None,
        language=plan.language,
        texts={name: getattr(copy, name) for name in ("headline", "tagline", "cta", "description")},
        copy_source=copy_source,
    )
    scene |= {"badge": copy.badge or "", "contact": _contact(brand)}
    empty = {slot for slot in (Slot.TAGLINE, Slot.BADGE, Slot.CONTACT) if not scene[slot]}
    empty |= set() if scene["logo_key"] else {Slot.LOGO}
    most = playbook.copy_rules.reading_levels[segment.reading_level].text_pieces
    scene["design"] = {
        "playbook_version": plan.playbook_version,
        "archetype": variant.archetype_id,
        "type_pair": variant.type_pair,
        "colors": variant.palette_roles.model_dump(),
        "slots": [slot.value for slot in shown_slots(goal, frozenset(Slot) - empty, most)],
    }
    return scene


def shown_slots(goal: Goal, filled: frozenset[Slot], most: int) -> tuple[Slot, ...]:
    """The slots an ad for this goal uses, the most important one first.

    Args:
        goal: The goal, which says what is needed and what may go.
        filled: The slots there is something for.
        most: How many pieces with words the reader may get.
    """
    room = most - goal.required_texts()
    shown = []
    for slot in goal.hierarchy:
        if slot not in filled:
            continue
        if slot in goal.optional and slot not in PICTURE_SLOTS:
            if room <= 0:
                continue
            room -= 1
        shown.append(slot)
    return tuple(shown)


def _contact(brand: BrandRecord) -> str:
    """The WhatsApp number of the brand, or else the name of its page."""
    if number := getattr(brand, "whatsapp", None):
        return f"WhatsApp {number}"
    return getattr(brand, "page_name", None) or ""
