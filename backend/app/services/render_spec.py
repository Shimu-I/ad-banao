"""The render spec: the renderer's own constants as data, so no client keeps a copy of them (ADR 0041)."""

import hashlib
import io
from functools import lru_cache

from PIL import Image

from app.ai.playbook.loader import load_playbook
from app.ai.playbook.model import Align
from app.core.errors import NotFoundError
from app.domain.catalog import AdSize
from app.domain.sentences import say
from app.rendering import layout
from app.rendering.backgrounds import BACKGROUNDS, load_background
from app.rendering.fonts import FONTS
from app.rendering.render import PREVIEW_MAX_SIDE
from app.rendering.scene import FONT_PCT, LAYOUTS, RENDERER_VERSION, SIZES, TEMPLATES
from app.schemas.render import (
    ArchetypeSpec,
    ArrangementSpec,
    BackgroundSpec,
    FontSpec,
    LimitsSpec,
    RenderSpec,
    SizeSpec,
    SlotSpec,
    SlotsSpec,
    TemplateSpec,
)
from app.services.uploads import Picture

THUMBNAIL_SIDE = 400  # pixels


@lru_cache(maxsize=1)
def render_spec() -> RenderSpec:
    """The spec of this build; it only changes with a deploy, so it is built once."""
    return build_spec()


def build_spec() -> RenderSpec:
    """Build the spec from the renderer's constants; its version is a hash of everything else in it."""
    spec = RenderSpec(
        version="",
        renderer_version=RENDERER_VERSION,
        sizes=[
            SizeSpec(key=AdSize(key), label=label, width=width, height=height)
            for key, (width, height, label) in SIZES.items()
        ],
        archetypes=[
            ArchetypeSpec(key="classic", label="Classic", layouts={AdSize(size): _slots(size) for size in LAYOUTS})
        ],
        arrangements=_arrangements(),
        templates=[
            TemplateSpec(key=key, label=key.capitalize(), background=background, text=text, accent=accent)
            for key, (background, text, accent) in TEMPLATES.items()
        ],
        backgrounds=[
            BackgroundSpec(key=key, label=label, image_url=f"/api/v1/render/background?key={key}")
            for key, label in BACKGROUNDS.items()
        ],
        fonts=[FontSpec(family=font.family, languages=list(font.languages)) for font in FONTS.values()],
        limits=LimitsSpec(
            max_position=layout.MAX_POSITION,
            min_text_width=layout.MIN_TEXT_WIDTH,
            min_photo_size=layout.MIN_PHOTO_SIZE,
            min_font_size=layout.MIN_FONT_SIZE,
            max_font_size=layout.MAX_FONT_SIZE,
            max_zoom=layout.MAX_ZOOM,
            max_extras=layout.MAX_EXTRAS,
            max_extra_text=layout.MAX_EXTRA_TEXT,
            preview_max_side=PREVIEW_MAX_SIDE,
        ),
    )
    version = hashlib.sha256(spec.model_dump_json().encode()).hexdigest()[:16]
    return spec.model_copy(update={"version": version})


def _arrangements() -> list[ArrangementSpec]:
    playbook = load_playbook()
    return [
        ArrangementSpec(
            key=one.id,
            playbook_version=playbook.version,
            centred=one.align == Align.CENTER,
            layouts={
                size: {
                    slot.value: SlotSpec(x=box.x, y=box.y, w=box.w, h=box.h, fs=box.font_size)
                    for slot, box in slots.items()
                }
                for size, slots in one.layouts.items()
            },
        )
        for one in playbook.archetypes
    ]


def _slots(size: str) -> SlotsSpec:
    slots = {
        piece: SlotSpec(**dict(zip(("x", "y", "w", "h"), box, strict=False)), fs=FONT_PCT[size].get(piece))
        for piece, box in LAYOUTS[size].items()
    }
    return SlotsSpec(**slots)


@lru_cache(maxsize=len(BACKGROUNDS))
def background_thumbnail(key: str) -> Picture:
    """A small copy of a listed background, for choosing one.

    Raises:
        NotFoundError: The key is not on the list.
    """
    if key not in BACKGROUNDS:
        raise NotFoundError(say("missing.background"))
    with Image.open(io.BytesIO(load_background(key))) as picture:
        picture.thumbnail((THUMBNAIL_SIDE, THUMBNAIL_SIDE))
        out = io.BytesIO()
        picture.convert("RGB").save(out, "JPEG", quality=80)
    return Picture(out.getvalue(), "image/jpeg")
