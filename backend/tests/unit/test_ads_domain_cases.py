"""The saved ad's scene: the UT-AD cases from docs/testing/unit.md."""

import io
from decimal import Decimal
from types import SimpleNamespace

import pytest
from PIL import Image

from app.domain.ads import SceneError, build_scene, content_hash, store_png
from app.rendering.backgrounds import BACKGROUNDS
from app.rendering.drawing import check_choices, render_scene
from app.rendering.scene import SIZES, TEMPLATES


class MemoryStorage:
    """A blob store in a dict that counts writes."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.puts = 0

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.puts += 1
        self.files[key] = data

    def get(self, key: str) -> bytes | None:
        return self.files.get(key)

    def exists(self, key: str) -> bool:
        return key in self.files


def scene_for(product: SimpleNamespace, storage: MemoryStorage) -> dict[str, object]:
    buffer = io.BytesIO()
    Image.new("RGB", (900, 900), (20, 90, 160)).save(buffer, "PNG")
    storage.put(product.image_path, buffer.getvalue(), "image/png")
    texts = {"headline": "Mustard oil", "tagline": "Cold pressed", "cta": "Order now", "description": "Mustard oil."}
    return build_scene(
        product,
        SimpleNamespace(name="Shonar Gram", logo_path=None),
        size="fb",
        template="forest",
        background=None,
        language="en",
        texts=texts,
        copy_source="basic",
    )


def product() -> SimpleNamespace:
    return SimpleNamespace(
        id=1, price=Decimal("285"), original_price=None, currency="BDT", unit="500 g", image_path="products/p.png"
    )


@pytest.mark.tc("UT-AD-001")
def test_the_scene_keeps_the_price_it_was_made_with():
    item = product()
    scene = scene_for(item, MemoryStorage())

    item.price = Decimal("300")

    assert scene["price"] == "৳285"


@pytest.mark.tc("UT-AD-002")
@pytest.mark.parametrize(
    ("size", "template", "background", "options"),
    [("tiktok", "forest", None, SIZES), ("fb", "neon", None, TEMPLATES), ("fb", "forest", "space", BACKGROUNDS)],
    ids=["size", "template", "background"],
)
def test_an_unknown_choice_names_the_valid_options(size, template, background, options):
    with pytest.raises(SceneError) as error:
        check_choices(size, template, background)

    assert all(option in str(error.value) for option in options)


@pytest.mark.tc("UT-AD-003")
def test_the_content_hash_follows_the_scene_and_the_png():
    storage = MemoryStorage()
    scene = scene_for(product(), storage)
    png = render_scene(scene, storage)

    hashes = {
        content_hash(scene, png),
        content_hash({**scene, "headline": "Changed"}, png),
        content_hash(scene, png + b"x"),
    }

    assert len(hashes) == 3
    assert content_hash(dict(scene), bytes(png)) == content_hash(scene, png)


@pytest.mark.tc("UT-AD-004")
def test_the_png_key_is_content_addressed_and_written_once():
    storage = MemoryStorage()

    first, second = store_png(storage, b"png bytes"), store_png(storage, b"png bytes")

    assert first == second
    assert storage.puts == 1
