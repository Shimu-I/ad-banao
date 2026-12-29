"""The palette engine (P5-05): colour maths against known values, and readable colours from any swatches."""

from itertools import product
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.ai.playbook.loader import load_playbook
from app.domain.palette import Oklch, Palette, blend, contrast, derive_palette, from_hex, to_hex

RULES = SimpleNamespace(body_contrast=4.5, large_contrast=3.0, occasion_share=0.6)
colours = st.integers(0, 0xFFFFFF).map("#{:06x}".format)
swatches = st.lists(colours, min_size=1, max_size=5)


def problems(palette, rules=RULES):
    """The pairs of roles that are too close to each other."""
    needed = {
        ("text", "background"): rules.body_contrast,
        ("text", "surface"): rules.body_contrast,
        ("on_accent", "accent"): rules.body_contrast,
        ("accent", "background"): rules.large_contrast,
        ("accent", "surface"): rules.large_contrast,
    }
    found = {pair: contrast(getattr(palette, pair[0]), getattr(palette, pair[1])) for pair in needed}
    return {pair: value for pair, value in found.items() if value < needed[pair]}


@pytest.mark.parametrize(
    ("one", "other", "expected"),
    [
        ("#000000", "#ffffff", 21),
        ("#777777", "#ffffff", 4.478),
        ("#ff0000", "#ffffff", 3.998),
        ("#123456", "#123456", 1),
    ],
)
def test_contrast_is_the_one_of_wcag(one, other, expected):
    assert contrast(one, other) == pytest.approx(expected, abs=0.001)
    assert contrast(other, one) == contrast(one, other)


@pytest.mark.parametrize(
    ("colour", "lightness", "chroma", "hue"),
    [("#ff0000", 0.628, 0.2577, 29.23), ("#00ff00", 0.8664, 0.2948, 142.5), ("#0000ff", 0.452, 0.3132, 264.05)],
)
def test_oklch_has_the_known_values(colour, lightness, chroma, hue):
    found = from_hex(colour)

    assert (found.lightness, found.chroma) == pytest.approx((lightness, chroma), abs=0.001)
    assert found.hue == pytest.approx(hue, abs=0.1)


@given(colours)
def test_a_colour_survives_the_way_there_and_back(colour):
    assert to_hex(from_hex(colour)) == colour


def test_a_colour_no_screen_can_show_loses_chroma_and_keeps_its_hue():
    shown = from_hex(to_hex(Oklch(0.7, 0.4, 150)))

    assert shown.lightness == pytest.approx(0.7, abs=0.01)
    assert shown.hue == pytest.approx(150, abs=2)
    assert shown.chroma < 0.4


@given(swatches, st.just(()) | swatches)
def test_every_pair_is_readable_whatever_the_swatches(brand, occasion):
    palette = derive_palette(brand, RULES, occasion)

    assert problems(palette) == {}
    assert derive_palette(brand, RULES, occasion) == palette


@given(st.integers(0, 255))
def test_every_grey_alone_gives_a_readable_palette(level):
    assert problems(derive_palette([f"#{level:02x}{level:02x}{level:02x}"], RULES)) == {}


def test_the_whole_playbook_gives_readable_palettes():
    playbook = load_playbook()

    for look, occasion in product(playbook.looks, (None, *playbook.occasions)):
        colours_of_occasion = occasion.swatches if occasion else ()
        palette = derive_palette(look.swatches, playbook.palette_rules, colours_of_occasion)
        assert problems(palette, playbook.palette_rules) == {}, (look.id, occasion and occasion.id)


def test_swatches_that_are_readable_already_are_used_as_they_are():
    palette = derive_palette(["#f7f7f5", "#1f2933", "#2563eb"], RULES)

    assert (palette.background, palette.text, palette.accent) == ("#f7f7f5", "#1f2933", "#2563eb")
    assert palette.on_accent == "#f7f7f5"
    assert palette.surface != palette.background


def test_one_strong_colour_becomes_the_accent_on_a_light_tint():
    palette = derive_palette(["#c8102e"], RULES)

    assert palette.accent == "#c8102e"
    assert from_hex(palette.background).lightness > 0.95


def test_an_accent_that_is_too_close_changes_its_lightness_and_not_its_hue():
    palette = derive_palette(["#ffffff", "#ffd400"], RULES)

    before, after = from_hex("#ffd400"), from_hex(palette.accent)
    assert after.lightness < before.lightness
    assert after.hue == pytest.approx(before.hue, abs=2)
    assert contrast(palette.accent, palette.surface) < 3.2  # no darker than it has to be


def test_an_occasion_gives_the_ground_and_shares_the_accent_with_the_brand():
    eid = ["#0b6b3a", "#d4a017", "#fff8e7"]

    red, blue = (derive_palette(["#ffffff", brand], RULES, eid) for brand in ("#c8102e", "#1d4e89"))

    assert red.background == blue.background == "#0b6b3a"
    assert red.accent != blue.accent


def test_the_share_of_the_occasion_is_the_one_of_the_rules():
    brand, occasion = Oklch(0.5, 0.1, 350), Oklch(0.7, 0.2, 4)

    assert blend(brand, occasion, 0) == brand
    assert blend(brand, occasion, 1) == occasion
    middle = blend(brand, occasion, 0.5)
    assert (middle.lightness, middle.chroma, middle.hue) == pytest.approx((0.6, 0.15, 357))  # the short way round


@given(colours)
def test_a_brand_never_turns_an_occasion_into_a_strange_colour(brand):
    gold = from_hex("#d4a017")

    hue = blend(from_hex(brand), gold, 0.6).hue

    assert abs((hue - gold.hue + 180) % 360 - 180) <= 15.001  # still gold, not the green between blue and gold


def test_a_grey_has_no_hue_to_blend():
    assert blend(Oklch(0.5, 0, 0), Oklch(0.7, 0.2, 140), 0.6).hue == 140
    assert blend(Oklch(0.7, 0.2, 140), Oklch(0.5, 0, 0), 0.6).hue == 140


def test_capitals_and_repeated_swatches_change_nothing():
    assert derive_palette(["#F7F7F5", "#f7f7f5", "#2563EB"], RULES) == derive_palette(["#f7f7f5", "#2563eb"], RULES)


@pytest.mark.parametrize("wrong", [[], ["#fff"], ["red"], ["#12345g"], ["#111111"] * 6])
def test_wrong_swatches_are_refused(wrong):
    with pytest.raises(ValueError, match=r"swatches|colour"):
        derive_palette(wrong, RULES)


def test_a_contrast_that_some_colours_cannot_reach_is_refused():
    rules = SimpleNamespace(body_contrast=7, large_contrast=3.0, occasion_share=0.6)

    with pytest.raises(ValueError, match="contrast"):
        derive_palette(["#777777"], rules)


def test_a_palette_has_the_five_roles():
    assert list(Palette.__dataclass_fields__) == ["background", "surface", "text", "accent", "on_accent"]
