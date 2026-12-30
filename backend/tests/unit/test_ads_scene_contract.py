"""UT-AD-001/002: the saved scene, choice validation and what render_scene hands to the renderer."""

from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from app.domain.ads import SCENE_VERSION, SceneError, build_scene
from app.rendering import drawing
from app.rendering.backgrounds import load_background
from app.rendering.drawing import check_choices, render_scene
from app.rendering.scene import AdScene

TEXTS = {"headline": "Mustard Oil", "tagline": "Pure", "cta": "Buy", "description": "Cold pressed."}
AI_KEY = "ai:backgrounds/" + "a" * 64 + ".png"


def _product(**changes: object) -> SimpleNamespace:
    facts: dict[str, object] = {
        "id": 7,
        "price": Decimal("285"),
        "original_price": Decimal("320"),
        "currency": "BDT",
        "unit": "500 ml",
        "image_path": "products/7.jpg",
    }
    facts.update(changes)
    return SimpleNamespace(**facts)


BRAND = SimpleNamespace(name="Shonar Gram", logo_path="logos/3.png")


def _scene(product: SimpleNamespace, brand: SimpleNamespace = BRAND, background: str | None = None) -> dict[str, Any]:
    return build_scene(
        product,
        brand,
        size="ig",
        template="sage",
        background=background,
        language="bn",
        texts=TEXTS,
        copy_source="groq",
    )


@pytest.mark.tc("UT-AD-001")
def test_the_scene_holds_every_fact_with_prices_as_text():
    assert _scene(_product()) == {
        "version": SCENE_VERSION,
        "product_id": 7,
        "size": "ig",
        "template": "sage",
        "background": None,
        "language": "bn",
        "headline": "Mustard Oil",
        "tagline": "Pure",
        "cta": "Buy",
        "description": "Cold pressed.",
        "copy_source": "groq",
        "price": "৳285",
        "original_price": "৳320",
        "unit": "500 ml",
        "brand_name": "Shonar Gram",
        "photo_key": "products/7.jpg",
        "logo_key": "logos/3.png",
    }
    assert SCENE_VERSION == 1


@pytest.mark.tc("UT-AD-001")
def test_optional_facts_become_empty_text():
    scene = _scene(_product(original_price=None, unit=None, currency="USD"), SimpleNamespace(name="B", logo_path=None))

    assert (scene["price"], scene["original_price"], scene["unit"], scene["logo_key"]) == ("$285", "", "", None)


@pytest.mark.tc("UT-AD-001")
def test_a_product_without_a_price_has_no_scene():
    with pytest.raises(SceneError, match=r"^The product has no price\. Add the price first\.$"):
        _scene(_product(price=None))


@pytest.mark.tc("UT-AD-002")
@pytest.mark.parametrize(
    ("size", "template", "background", "message"),
    [
        ("tiktok", "forest", None, "Unknown size 'tiktok'. Choose one of: fb, ig, story, banner."),
        ("fb", "neon", None, "Unknown colour set 'neon'. Choose one of: forest, cream, sunrise, midnight, sage."),
        (
            "fb",
            "forest",
            "space",
            "Unknown background 'space'. Choose one of: autumn-leaves, teal-wash, tricolour-brush, green-yellow.",
        ),
        ("fb", "forest", "ai:backgrounds/xyz.png", None),
    ],
)
def test_unknown_choices_name_the_valid_ones(size, template, background, message):
    expected = message or (
        "Unknown background 'ai:backgrounds/xyz.png'. "
        "Choose one of: autumn-leaves, teal-wash, tricolour-brush, green-yellow."
    )
    with pytest.raises(SceneError) as raised:
        check_choices(size, template, background)
    assert str(raised.value) == expected


@pytest.mark.tc("UT-AD-002")
@pytest.mark.parametrize("background", [None, "teal-wash", AI_KEY])
def test_known_choices_pass(background):
    check_choices("banner", "midnight", background)


class Storage:
    """An in-memory blob store that records every key asked for."""

    def __init__(self, blobs: dict[str, bytes]) -> None:
        self.blobs, self.asked = blobs, []

    def get(self, key: str) -> bytes | None:
        self.asked.append(key)
        return self.blobs.get(key)


@pytest.fixture
def drawn(monkeypatch) -> list[AdScene]:
    scenes: list[AdScene] = []

    def fake_render(scene: AdScene) -> bytes:
        scenes.append(scene)
        return b"PNG"

    monkeypatch.setattr(drawing, "render_ad", fake_render)
    return scenes


@pytest.mark.tc("UT-AD-001")
def test_render_scene_draws_the_saved_words_and_prices_with_the_stored_pictures(drawn):
    scene = {**_scene(_product(), background="teal-wash"), "layout": {"extras": []}}
    storage = Storage({"products/7.jpg": b"photo", "logos/3.png": b"logo"})

    assert render_scene(scene, storage) == b"PNG"
    assert drawn == [
        AdScene(
            headline="Mustard Oil",
            tagline="Pure",
            cta="Buy",
            price="৳285",
            brand_name="Shonar Gram",
            original_price="৳320",
            unit="500 ml",
            size="ig",
            template="sage",
            photo=b"photo",
            background=load_background("teal-wash"),
            logo=b"logo",
            layout={"extras": []},
        )
    ]
    assert storage.asked == ["products/7.jpg", "logos/3.png"]


@pytest.mark.tc("UT-AD-001")
def test_an_old_scene_without_optional_keys_still_draws(drawn):
    scene = {key: value for key, value in _scene(_product()).items() if key not in {"original_price", "unit"}}
    scene["logo_key"] = None

    render_scene(scene, Storage({"products/7.jpg": b"photo"}))

    assert (drawn[0].original_price, drawn[0].unit, drawn[0].logo, drawn[0].background, drawn[0].layout) == (
        "",
        "",
        None,
        None,
        None,
    )


@pytest.mark.tc("UT-AD-001")
def test_an_ai_background_is_read_from_storage_without_its_prefix(drawn):
    render_scene(_scene(_product(), background=AI_KEY), Storage({"products/7.jpg": b"p", AI_KEY[3:]: b"painted"}))

    assert drawn[0].background == b"painted"


@pytest.mark.tc("UT-AD-001")
@pytest.mark.parametrize(
    ("blobs", "background", "message"),
    [
        ({}, None, "The product photo is missing. Add the photo again."),
        ({"products/7.jpg": b"p"}, AI_KEY, "The AI background is missing. Choose another background."),
    ],
)
def test_a_missing_picture_is_a_scene_error(drawn, blobs, background, message):
    with pytest.raises(SceneError) as raised:
        render_scene(_scene(_product(), background=background), Storage(blobs))

    assert str(raised.value) == message
    assert drawn == []


@pytest.mark.tc("UT-AD-001")
def test_a_scene_without_a_photo_key_is_a_scene_error(drawn):
    storage = Storage({"products/7.jpg": b"p"})

    with pytest.raises(SceneError, match="photo is missing"):
        render_scene({**_scene(_product()), "photo_key": ""}, storage)
    assert storage.asked == []


@pytest.mark.tc("UT-AD-002")
def test_render_scene_checks_the_choices_first(drawn):
    storage = Storage({"products/7.jpg": b"p"})

    with pytest.raises(SceneError, match="Unknown size"):
        render_scene({**_scene(_product()), "size": "tiktok"}, storage)
    assert storage.asked == []
