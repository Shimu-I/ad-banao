"""Turning a saved ad into a picture, and back.

An ad is saved as a *scene*: a small JSON dictionary with everything needed to draw it again (the words, the size,
the colour set, the chosen background, the price as it was when the ad was made, and the key of the user's photo).
The rendered PNG is stored next to it. Editing an ad changes the scene and draws it again, so the original photo is
never touched and nothing depends on a flattened image.
"""

import hashlib
import json
from typing import Any

from app.domain.ai_background import KEY_PATTERN
from app.domain.generation import money
from app.domain.records import BlobStore, BrandRecord, ProductRecord
from app.rendering.backgrounds import BACKGROUNDS, load_background
from app.rendering.render import render_ad
from app.rendering.scene import SIZES, TEMPLATES, AdScene

SCENE_VERSION = 1
TEXT_FIELDS = ("headline", "tagline", "cta", "description")


class SceneError(Exception):
    """The scene cannot be drawn (for example, the photo is gone). The message is safe to show."""


def build_scene(
    product: ProductRecord,
    brand: BrandRecord,
    *,
    size: str,
    template: str,
    background: str | None,
    language: str,
    texts: dict[str, str],
    copy_source: str,
) -> dict[str, Any]:
    """Everything needed to draw the ad.

    Prices are written as text now, so a later price change does not rewrite an old ad.

    Raises:
        SceneError: The product has no price (the readiness check blocks this before an ad is made).
    """
    if product.price is None:
        raise SceneError("The product has no price. Add the price first.")
    return {
        "version": SCENE_VERSION,
        "product_id": product.id,
        "size": size,
        "template": template,
        "background": background,
        "language": language,
        "headline": texts["headline"],
        "tagline": texts["tagline"],
        "cta": texts["cta"],
        "description": texts["description"],
        "copy_source": copy_source,
        "price": money(product.price, product.currency),
        "original_price": money(product.original_price, product.currency) if product.original_price else "",
        "unit": product.unit or "",
        "brand_name": brand.name,
        "photo_key": product.image_path,
        "logo_key": brand.logo_path,
    }


def check_choices(size: str, template: str, background: str | None) -> None:
    """Raise SceneError unless the size, colour set and background are ones the renderer knows."""
    if size not in SIZES:
        raise SceneError(f"Unknown size {size!r}. Choose one of: {', '.join(SIZES)}.")
    if template not in TEMPLATES:
        raise SceneError(f"Unknown colour set {template!r}. Choose one of: {', '.join(TEMPLATES)}.")
    if background is not None and background not in BACKGROUNDS and not KEY_PATTERN.match(background):
        raise SceneError(f"Unknown background {background!r}. Choose one of: {', '.join(BACKGROUNDS)}.")


def _background_bytes(key: str | None, storage: BlobStore) -> bytes | None:
    if not key:
        return None
    if KEY_PATTERN.match(key):  # a picture an AI painted for this ad
        data = storage.get(key[3:])
        if data is None:
            raise SceneError("The AI background is missing. Choose another background.")
        return data
    return load_background(key)


def render_scene(scene: dict[str, Any], storage: BlobStore) -> bytes:
    """Draw the saved scene as PNG bytes."""
    check_choices(scene["size"], scene["template"], scene.get("background"))
    photo = storage.get(scene["photo_key"]) if scene.get("photo_key") else None
    if photo is None:
        raise SceneError("The product photo is missing. Add the photo again.")
    background = _background_bytes(scene.get("background"), storage)
    logo = storage.get(scene["logo_key"]) if scene.get("logo_key") else None
    return render_ad(
        AdScene(
            headline=scene["headline"],
            tagline=scene["tagline"],
            cta=scene["cta"],
            price=scene["price"],
            brand_name=scene["brand_name"],
            original_price=scene.get("original_price", ""),
            unit=scene.get("unit", ""),
            size=scene["size"],
            template=scene["template"],
            photo=photo,
            background=background,
            logo=logo,
            layout=scene.get("layout"),
        )
    )


def content_hash(scene: dict[str, Any], png: bytes) -> str:
    """Changes whenever the words, the choices or the picture change. An approval is tied to this value."""
    digest = hashlib.sha256()
    digest.update(json.dumps(scene, sort_keys=True, ensure_ascii=False).encode())
    digest.update(hashlib.sha256(png).digest())
    return digest.hexdigest()


def store_png(storage: BlobStore, png: bytes) -> str:
    """Keep the picture under a key made from its own hash, and return the key."""
    key = f"ads/{hashlib.sha256(png).hexdigest()}.png"
    if not storage.exists(key):
        storage.put(key, png, "image/png")
    return key
