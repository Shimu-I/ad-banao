"""Drawing a saved ad again: the scene, the background choices and the content hash. No database needed."""

import io
from decimal import Decimal
from types import SimpleNamespace

import pytest

pytest.importorskip("PIL")
pytest.importorskip("pydantic")

from PIL import Image

from app.domain.ads import SceneError, build_scene, content_hash, scene_text, store_png
from app.rendering.backgrounds import BACKGROUNDS, load_background
from app.rendering.drawing import check_choices, render_scene
from app.schemas.ads import AdCreate, AdUpdate


class MemoryStorage:
    def __init__(self):
        self.files = {}

    def put(self, key, data, content_type):
        self.files[key] = data

    def get(self, key):
        return self.files.get(key)

    def exists(self, key):
        return key in self.files


def photo_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (900, 900), (20, 90, 160)).save(buf, "PNG")
    return buf.getvalue()


def make_scene(storage, **kw):
    storage.put("products/abc.png", photo_bytes(), "image/png")
    product = SimpleNamespace(
        id=7,
        price=Decimal("285.00"),
        original_price=Decimal("350.00"),
        currency="BDT",
        unit="500 g",
        image_path="products/abc.png",
    )
    brand = SimpleNamespace(name="Shonar Gram", logo_path=None)
    texts = dict(headline="Pure mustard oil", tagline="Cold pressed.", cta="Order now", description="Pure mustard oil.")
    base = dict(size="fb", template="forest", background=None, language="en", texts=texts, copy_source="basic")
    return build_scene(product, brand, **{**base, **kw})


@pytest.mark.tc("UT-AD-001")
def test_the_scene_keeps_the_price_as_text_and_the_photo_key():
    scene = make_scene(MemoryStorage())
    assert scene["price"] == "৳285"
    assert scene["original_price"] == "৳350"
    assert scene["photo_key"] == "products/abc.png"
    assert scene["brand_name"] == "Shonar Gram"


@pytest.mark.tc("UT-RND-007")
def test_a_scene_is_drawn_at_the_chosen_size():
    storage = MemoryStorage()
    png = render_scene(make_scene(storage, size="ig"), storage)
    assert Image.open(io.BytesIO(png)).size == (1080, 1080)


@pytest.mark.tc("UT-RND-015")
@pytest.mark.parametrize("key", list(BACKGROUNDS))
def test_every_listed_background_exists_and_can_be_drawn(key):
    assert Image.open(io.BytesIO(load_background(key))).size[0] > 500
    storage = MemoryStorage()
    plain = render_scene(make_scene(storage), storage)
    with_picture = render_scene(make_scene(storage, background=key), storage)
    assert with_picture != plain


@pytest.mark.tc("UT-AD-002")
def test_an_unknown_background_is_refused_and_cannot_name_a_path():
    with pytest.raises(KeyError):
        load_background("../../etc/passwd")
    with pytest.raises(SceneError):
        check_choices("fb", "forest", "../x")
    with pytest.raises(SceneError):
        check_choices("huge", "forest", None)
    with pytest.raises(SceneError):
        check_choices("fb", "neon", None)


@pytest.mark.tc("UT-RND-010")
def test_a_missing_photo_is_a_clear_error():
    storage = MemoryStorage()
    scene = make_scene(storage)
    storage.files.clear()
    with pytest.raises(SceneError, match="photo"):
        render_scene(scene, storage)


@pytest.mark.tc("UT-AD-001")
def test_a_text_is_read_from_the_scene_only_when_it_is_a_text():
    scene = {
        "headline": "তাজা",
        "tagline": 5,
        "description": None,
        "language": ["en"],
    }  # a restored file can say anything
    names = ("headline", "tagline", "description", "language", "template")
    assert [scene_text(scene, name) for name in names] == ["তাজা", None, None, None, None]
    assert scene_text(None, "headline") is None


@pytest.mark.tc("UT-AD-003")
def test_the_hash_changes_when_the_words_or_the_picture_change():
    storage = MemoryStorage()
    scene = make_scene(storage)
    png = render_scene(scene, storage)
    base = content_hash(scene, png)
    assert content_hash(scene, png) == base
    assert content_hash({**scene, "headline": "Changed"}, png) != base
    assert content_hash(scene, png + b"x") != base


@pytest.mark.tc("UT-AD-004")
def test_the_picture_is_stored_under_a_key_made_from_its_own_hash():
    storage = MemoryStorage()
    key = store_png(storage, b"abc")
    assert key.startswith("ads/")
    assert key.endswith(".png")
    assert store_png(storage, b"abc") == key
    assert len(storage.files) == 1


@pytest.mark.tc("SEC-AUTHZ-003", "UT-AD-005")
def test_blank_text_means_not_given_and_unknown_fields_are_refused():
    assert AdCreate(headline="   ").headline is None
    assert AdUpdate(background=None).model_dump(exclude_unset=True) == {"background": None}
    assert AdUpdate().model_dump(exclude_unset=True) == {}
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        AdCreate(price="1")
