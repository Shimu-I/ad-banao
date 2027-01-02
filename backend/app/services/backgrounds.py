"""BackgroundService: finds what stands behind each variant of a plan (P5-13, ADR 0052).

A ready picture of the library comes first, then one painted by an AI, then one the app draws itself, so there always is
one. Painting takes seconds: call this from a job, with no transaction open.
"""

import logging
import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from app.ai.planner.backdrop import painting_prompt, wanted_backdrop
from app.ai.planner.spec import DesignSpec
from app.ai.router import AiRouter, AiTask
from app.core.config import Settings
from app.core.errors import QuotaExceededError
from app.domain.ai_background import STORED_PREFIX, AiBackgroundError
from app.domain.backdrops import LibraryPicture, best_match
from app.domain.catalog import BackgroundSource, FileKind
from app.domain.images import ImageInfo, ImageRejected, inspect_image
from app.domain.palette import Palette
from app.domain.quotas import QuotaKind
from app.providers import backgrounds as painter
from app.providers.vision import shows_unwanted
from app.rendering.backdrop import draw_backdrop
from app.rendering.backgrounds import LIBRARY
from app.repositories import LibraryRepository
from app.services.files import StorageService, StoredImage
from app.services.paintings import paint
from app.services.quotas import QuotaService
from app.services.uow import UnitOfWork
from app.storage import Storage

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Backdrop:
    """The background of one variant.

    Attributes:
        key: What the scene stores as its "background".
        source: Where it really came from; the plan may have hoped for something else.
        image: The stored picture, to be registered with the ad that uses it; None for one of the library.
    """

    key: str
    source: BackgroundSource
    image: StoredImage | None = None


class _NoPaintingError(Exception):
    """There will be no painting for the rest of this plan; the message says why, for the log."""


class BackgroundService:
    """Backgrounds for one request or job.

    Args:
        units: Opens a unit of work, for the person's daily allowance.
        storage: Where pictures are kept.
        ai_router: Looks for text in a painted picture.
        settings: The painter's keys and the allowance.
        library: The ready pictures; without it, those that came with the app and those the nightly job painted.
    """

    def __init__(
        self,
        units: Callable[[], UnitOfWork],
        storage: Storage,
        ai_router: AiRouter,
        settings: Settings,
        library: Sequence[LibraryPicture] | None = None,
    ) -> None:
        """Keep the resources."""
        self._units = units
        self._library = library
        self._files = StorageService(storage)
        self._ai_router = ai_router
        self._settings = settings
        self._quotas = QuotaService(units, settings)

    def choose(self, user_id: int, plan: DesignSpec) -> tuple[Backdrop, ...]:
        """A background for each variant, in their order; no two variants get the same library picture.

        A stored picture has no row in `files` yet: register it with the ad that is saved, or it is cleaned up after a
        day like every picture that nothing uses.
        """
        found: list[Backdrop] = []
        library = self._shuffled_library(plan)
        can_paint = painter.available(self._settings) and self._ai_router.is_set_up(AiTask.VISION)
        for number, variant in enumerate(plan.variants):
            if variant.background.source == BackgroundSource.PROCEDURAL:  # the plan wants it plain
                found.append(self._drawn(plan, number))
                continue
            if picture := best_match(library, wanted_backdrop(plan, number), {one.key for one in found}):
                found.append(Backdrop(picture.key, BackgroundSource.LIBRARY))
                continue
            painted = None
            if can_paint:
                try:
                    painted = self._painted(user_id, painting_prompt(plan, number))
                except _NoPaintingError as exc:
                    logger.warning("no more painted backgrounds for this plan: %s", exc)
                    can_paint = False
            found.append(painted or self._drawn(plan, number))
        return tuple(found)

    def _shuffled_library(self, plan: DesignSpec) -> list[LibraryPicture]:
        """The ready pictures in an order that is the plan's own, so equally good ones take turns between ads."""
        pictures = self._library
        if pictures is None:
            with self._units() as uow:
                pictures = (*LIBRARY, *LibraryRepository(uow.session).pictures())
        words = plan.variants[0].copy_en.headline
        return sorted(pictures, key=lambda one: zlib.crc32(f"{words} {one.key}".encode()))

    def _painted(self, user_id: int, prompt: str) -> Backdrop | None:
        """A painted picture without writing and objects; None when it has some.

        A failed painting is given back to the person's allowance. One with text is not: the free service was used.

        Raises:
            _NoPaintingError: The allowance is used up, the painter failed, or nobody could look for text.
        """
        try:
            with self._quotas.turn(user_id, QuotaKind.AI_BACKGROUND):
                data = paint(self._units, self._settings, prompt)
                info = inspect_image(data)
        except QuotaExceededError as exc:
            raise _NoPaintingError("the person's allowance for today is used up") from exc
        except (AiBackgroundError, ImageRejected) as exc:
            raise _NoPaintingError(str(exc)) from exc
        unwanted = shows_unwanted(self._ai_router, data)
        if unwanted is None:
            raise _NoPaintingError("nobody could say whether the picture is an empty background")
        if unwanted:
            logger.info("a painted background had writing or objects in it and was not used")
            return None
        return self._stored(data, info, BackgroundSource.GENERATED)

    def _drawn(self, plan: DesignSpec, number: int) -> Backdrop:
        variant = plan.variants[number]
        seed = zlib.crc32(f"{variant.archetype_id} {variant.palette} {number}".encode())
        data = draw_backdrop(Palette(**variant.palette_roles.model_dump()), plan.size, seed)
        return self._stored(data, inspect_image(data), BackgroundSource.PROCEDURAL)

    def _stored(self, data: bytes, info: ImageInfo, source: BackgroundSource) -> Backdrop:
        image = self._files.save(data, info, FileKind.BACKGROUND)
        return Backdrop(STORED_PREFIX + image.storage_key, source, image)
