"""Drawing a saved ad scene: check its choices against what the renderer knows, fetch its pictures, render the PNG.

The scene itself (a JSON dictionary) is built by the domain (app/domain/ads.py); this module is the bridge from that
dictionary to the renderer's `AdScene`, reading the stored photo, logo and background through a `BlobStore`.

A scene with a "design" is drawn in an arrangement of the playbook, all others in the one of app.rendering.scene. The
design names its choices by their ids: {"playbook_version": 1, "archetype": "frame", "type_pair": "warm", "colors":
{"background": "#fbf1e0", ...}, "slots": ["photo", "headline", ...]}; app/ai/planner/scene.py makes it from a plan.
It can also name objects to draw over the background, "shapes": {"names": ["lanterns", "moon"], "seed": 7}; designs from
before P6-11 have none.
"""

from dataclasses import fields, replace
from typing import Any

from app.ai.playbook.loader import PlaybookError, load_playbook
from app.ai.playbook.model import Slot
from app.domain.ads import SceneError
from app.domain.ai_background import KEY_PATTERN
from app.domain.palette import Palette
from app.domain.readability import MeasuredAd
from app.domain.records import BlobStore
from app.domain.sentences import say
from app.rendering.backgrounds import BACKGROUNDS, load_background
from app.rendering.compositor import Design, DesignedScene, measured_design, render_design
from app.rendering.product_pixels import compare, look_at
from app.rendering.render import PREVIEW_MAX_SIDE, measured_page, render, render_ad
from app.rendering.scene import SIZES, TEMPLATES, AdScene
from app.rendering.shapes import Shape


def check_choices(size: str, template: str, background: str | None) -> None:
    """Raise SceneError unless the size, colour set and background are ones the renderer knows."""
    if size not in SIZES:
        raise SceneError(say("ad.unknown_size", name=size, choices=", ".join(SIZES)))
    if template not in TEMPLATES:
        raise SceneError(say("ad.unknown_colours", name=template, choices=", ".join(TEMPLATES)))
    if background is not None and background not in BACKGROUNDS and not KEY_PATTERN.match(background):
        raise SceneError(say("ad.unknown_background", name=background, choices=", ".join(BACKGROUNDS)))


def _background_bytes(key: str | None, storage: BlobStore) -> bytes | None:
    if not key:
        return None
    if KEY_PATTERN.match(key):  # a picture an AI painted for this ad
        data = storage.get(key[3:])
        if data is None:
            raise SceneError(say("ad.choose_other_background"))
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


def measure_scene(scene: dict[str, Any], storage: BlobStore, saved: bytes | None = None) -> MeasuredAd:
    """Draw the scene once for the checks: how its words can be read, and whether the product looks like its photo.

    Args:
        scene: The ad.
        storage: Where its pictures are.
        saved: The finished picture that was saved; None to look at the product in the new drawing.

    Raises:
        SceneError: As for render_scene().
    """
    ready = _ad_scene(scene, storage)
    page = measured_design(ready) if isinstance(ready, DesignedScene) else measured_page(ready)
    placement = page.placement()
    if placement is None or ready.photo is None:
        return page.measured()
    if saved is None:
        look = compare(page.finished(), ready.photo, placement, ready.cutout)
    else:
        look = look_at(saved, SIZES[ready.size][:2], ready.photo, placement, ready.cutout)
    return replace(page.measured(), look=look)


def _ad_scene(scene: dict[str, Any], storage: BlobStore) -> AdScene:
    """The saved scene with its pictures fetched, ready for the renderer."""
    check_choices(scene["size"], scene["template"], scene.get("background"))
    photo = storage.get(scene["photo_key"]) if scene.get("photo_key") else None
    if photo is None:
        raise SceneError(say("ad.photo_missing"))
    cutout = storage.get(scene["cutout_key"]) if scene.get("cutout_key") else None
    if cutout is None and scene.get("cutout_key"):
        raise SceneError(say("ad.cutout_missing"))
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
            shapes=tuple(Shape(name) for name in stored["shapes"]["names"]) if "shapes" in stored else (),
            shape_seed=int(stored["shapes"]["seed"]) if "shapes" in stored else 0,
        )
    except (PlaybookError, KeyError, TypeError, ValueError) as exc:
        raise SceneError(say("ad.design_unknown")) from exc
