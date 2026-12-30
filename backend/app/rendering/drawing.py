"""Drawing a saved ad scene: check its choices against what the renderer knows, fetch its pictures, render the PNG.

The scene itself (a JSON dictionary) is built by the domain (app/domain/ads.py); this module is the bridge from that
dictionary to the renderer's `AdScene`, reading the stored photo, logo and background through a `BlobStore`.
"""

from typing import Any

from app.domain.ads import SceneError
from app.domain.ai_background import KEY_PATTERN
from app.domain.records import BlobStore
from app.rendering.backgrounds import BACKGROUNDS, load_background
from app.rendering.render import PREVIEW_MAX_SIDE, render, render_ad
from app.rendering.scene import SIZES, TEMPLATES, AdScene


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
    """Draw the saved scene as PNG bytes.

    Raises:
        SceneError: A choice is unknown, or the photo or the AI background is missing from storage.
    """
    return render_ad(_ad_scene(scene, storage))


def preview_scene(scene: dict[str, Any], storage: BlobStore) -> bytes:
    """Draw the scene as a small PNG: the picture render_scene() makes, scaled down.

    Raises:
        SceneError: As for render_scene().
    """
    return render(_ad_scene(scene, storage), max_side=PREVIEW_MAX_SIDE).png


def _ad_scene(scene: dict[str, Any], storage: BlobStore) -> AdScene:
    """The saved scene with its pictures fetched, ready for the renderer."""
    check_choices(scene["size"], scene["template"], scene.get("background"))
    photo = storage.get(scene["photo_key"]) if scene.get("photo_key") else None
    if photo is None:
        raise SceneError("The product photo is missing. Add the photo again.")
    background = _background_bytes(scene.get("background"), storage)
    logo = storage.get(scene["logo_key"]) if scene.get("logo_key") else None
    return AdScene(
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
