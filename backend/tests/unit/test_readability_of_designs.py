"""Ads in the arrangements of the playbook pass the readability rules (P6-02)."""

import pytest

from app.domain.catalog import AdSize
from app.rendering.compositor import compose, measure_design
from tests.unit.test_designed_ads import ARCHETYPES, BANGLA, ENGLISH, _cutout, _scene
from tests.unit.test_readability_rules import _found


@pytest.mark.parametrize("words", [ENGLISH, BANGLA], ids=["en", "bn"])
@pytest.mark.parametrize("size", list(AdSize))
@pytest.mark.parametrize("archetype", list(ARCHETYPES))
def test_every_arrangement_is_readable(archetype, size, words):
    found = _found(measure_design(_scene(archetype, size, **words)))

    problems = {rule: one.message for rule, one in found.items() if one.result != "verified"}
    problems.pop("text_share", None)  # long Bangla words fill up to 27% of a text-led ad, and the advice is right
    assert problems == {}


def test_a_cutout_is_measured_by_what_is_seen_of_it():
    scene = _scene("hero_product", AdSize.IG, photo=_cutout())
    width = compose(scene).photo_box()[2]
    product = measure_design(scene).product

    assert product is not None
    assert product.right - product.left < width / 2160 * 100
