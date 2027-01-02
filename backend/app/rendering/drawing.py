"""Drawing a saved ad scene: check its choices against what the renderer knows, fetch its pictures, render the PNG.

The scene itself (a JSON dictionary) is built by the domain (app/domain/ads.py); this module is the bridge from that
dictionary to the renderer's `AdScene`, reading the stored photo, logo and background through a `BlobStore`.

A scene with a "design" is drawn in an arrangement of the playbook, all others in the one of app.rendering.scene. The
design names its choices by their ids: {"playbook_version": 1, "archetype": "frame", "type_pair": "warm", "colors":
{"background": "#fbf1e0", ...}, "slots": ["photo", "headline", ...]}; app/ai/planner/scene.py makes it from a plan.
"""

from dataclasses import fields
from typing import Any

from app.ai.playbook.loader import PlaybookError, load_playbook
from app.ai.playbook.model import Slot
from app.domain.ads import SceneError
from app.domain.ai_background import KEY_PATTERN
from app.domain.palette import Palette
from app.domain.records import BlobStore
from app.rendering.backgrounds import BACKGROUNDS, load_background
from app.rendering.compositor import Design, DesignedScene, render_design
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
    ready = _ad_scene(scene, storage)
    return render_design(ready).png if isinstance(ready, DesignedScene) else render_ad(ready)


def preview_scene(scene: dict[str, Any], storage: BlobStore) -> bytes:
    """Draw the scene as a small PNG: the picture render_scene() makes, scaled down.

    Raises:
        SceneError: As for render_scene().
    """
    ready = _ad_scene(scene, storage)
    if isinstance(ready, DesignedScene):
        return render_design(ready, max_side=PREVIEW_MAX_SIDE).png
    return render(ready, max_side=PREVIEW_MAX_SIDE).png


def _ad_scene(scene: dict[str, Any], storage: BlobStore) -> AdScene:
    """The saved scene with its pictures fetched, ready for the renderer."""
    check_choices(scene["size"], scene["template"], scene.get("background"))
    photo = storage.get(scene["photo_key"]) if scene.get("photo_key") else None
    if photo is None:
        raise SceneError("The product photo is missing. Add the photo again.")
    cutout = storage.get(scene["cutout_key"]) if scene.get("cutout_key") else None
    if cutout is None and scene.get("cutout_key"):
        raise SceneError("The photo without its background is missing. Show the original photo again.")
    background = _background_bytes(scene.get("background"), storage)
    logo = storage.get(scene["logo_key"]) if scene.get("logo_key") else None
    plain = AdScene(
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
        cutout=cutout,
        background=background,
        logo=logo,
        layout=scene.get("layout"),
    )
    if not scene.get("design"):
        return plain
    return DesignedScene(
        **{one.name: getattr(plain, one.name) for one in fields(plain)},
        design=_design(scene["design"]),
        badge=scene.get("badge", ""),
        contact=scene.get("contact", ""),
    )


def _design(stored: dict[str, Any]) -> Design:
    """The choices of a stored design, looked up in the version of the playbook it was made with."""
    try:
        playbook = load_playbook(stored["playbook_version"])
        archetypes = {one.id: one for one in playbook.archetypes}
        type_pairs = {one.id: one for one in playbook.type_pairs}
        return Design(
            archetype=archetypes[stored["archetype"]],
            type_pair=type_pairs[stored["type_pair"]],
            palette=Palette(**stored["colors"]),
            shown=frozenset(Slot(name) for name in stored["slots"]),
        )
    except (PlaybookError, KeyError, TypeError, ValueError) as exc:
        raise SceneError("The design of this ad is not known. Make the ad again.") from exc
