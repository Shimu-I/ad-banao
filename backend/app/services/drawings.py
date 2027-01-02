"""Drawing a scene and storing its picture, for saved ads and for the suggestions of a brief."""

from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any

from app.core.errors import ValidationFailedError
from app.domain.ads import SceneError, content_hash
from app.rendering.drawing import render_scene
from app.rendering.scene import SIZES
from app.services.files import StorageService, StoredImage
from app.storage import Storage


@dataclass(frozen=True)
class Drawing:
    """A scene drawn and stored, ready to be saved."""

    scene: dict[str, Any]
    image: StoredImage
    content_hash: str
    background: StoredImage | None = None  # painted or drawn for this scene


def draw_scene(
    scene: dict[str, Any],
    storage: Storage,
    drawing_turn: AbstractContextManager[object],
    background: StoredImage | None = None,
) -> Drawing:
    """Render the scene and store the PNG. Call it with no transaction open.

    Raises:
        ValidationFailedError: The scene cannot be drawn, for example because its photo is gone.
    """
    try:
        with drawing_turn:
            png = render_scene(scene, storage)
    except SceneError as exc:
        raise ValidationFailedError(exc.message) from exc
    width, height, _ = SIZES[scene["size"]]
    image = StorageService(storage).save_render(png, width, height)
    return Drawing(scene, image, content_hash(scene, png), background)
