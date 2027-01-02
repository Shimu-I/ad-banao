"""LibraryFill: paint tagged backgrounds for all ads with what is left of the day's free allowance (P5-14, ADR 0053).

It runs in the job worker, late in the UTC day. The worker does one job at a time, so between two pictures it looks
whether a person waits. A picture is kept only when it has the tone and colours it was asked for, looks like no other
one, and an AI that looked at it found no writing, object, person or flag. Pictures from before all of
that was asked are looked at again first.
"""

import logging
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from app.ai.planner.library import PER_THEME, Theme, library_prompt, library_tags, themes
from app.ai.router import AiRouter, AiTask
from app.core.config import Settings
from app.db.models import LibraryBackground
from app.domain.ai_background import AiBackgroundError
from app.domain.backdrops import alike, is_as_asked
from app.domain.catalog import CopySource, FileKind
from app.domain.images import ImageRejected, inspect_image
from app.domain.jobs import SystemJobKind, may_start
from app.jobs.queue import ClaimedJob, JobQueue
from app.jobs.worker import Handler
from app.providers import backgrounds as painter
from app.providers.vision import shows_unwanted
from app.rendering.picture_facts import picture_facts
from app.repositories import LibraryRepository
from app.services.files import StorageService
from app.services.paintings import PaintingsUsedUpError, paint
from app.services.uow import UnitOfWork
from app.storage import Storage

RESERVE = 10
"""Paintings, and Cloudflare calls of the router, that are left for people until midnight UTC."""

MISSES = 3
"""After so many pictures that could not be kept, a theme waits for another night."""

log = logging.getLogger(__name__)


class Stopped(StrEnum):
    """Why a night ended."""

    FULL = "full"  # no theme needs a picture that can be made tonight
    BUDGET = "budget"
    TIME = "time"  # a new UTC day began
    PERSON = "person"  # somebody's job waits
    FAILED = "failed"  # no painting, or nobody could look for writing in it


@dataclass(frozen=True)
class FillReport:
    """What a night did."""

    painted: int
    kept: int
    stopped: Stopped


class _CannotGoOnError(Exception):
    """The painter failed or nobody could look at its picture; the message says why, for the log."""


class LibraryFill:
    """Paints what the library lacks. No service is called inside a transaction.

    Args:
        units: Opens a unit of work.
        storage: Where pictures are kept.
        ai_router: Looks for writing in a picture; it also knows how much of the Cloudflare budget is used.
        settings: The painter's keys, the budgets and the switch.
    """

    def __init__(
        self, units: Callable[[], UnitOfWork], storage: Storage, ai_router: AiRouter, settings: Settings
    ) -> None:
        """Keep the resources."""
        self._units = units
        self._storage = storage
        self._files = StorageService(storage)
        self._ai_router = ai_router
        self._settings = settings

    @property
    def switched_on(self) -> bool:
        """Whether the setting allows it, there is a painter, and an AI can look at what it paints."""
        ai = self._settings.ai
        return ai.library_fill and painter.available(self._settings) and self._ai_router.is_set_up(AiTask.VISION)

    def run(self) -> FillReport:
        """Look at older pictures again, then paint new ones until something says stop; the numbers are logged."""
        if stopped := self._look_again():
            log.info("background library: painted=0 kept=0 stopped=%s", stopped)
            return FillReport(0, 0, stopped)
        with self._units() as uow:
            stored = LibraryRepository(uow.session).in_use()
            uow.session.expunge_all()  # they are read after the transaction
        have = Counter((one.look, one.occasion) for one in stored)
        misses: Counter[tuple[str | None, str | None]] = Counter()
        painted = kept = 0
        while (stopped := self._reason_to_stop()) is None:
            theme = _neediest(have, misses)
            if theme is None:
                stopped = Stopped.FULL
                break
            name = theme.look, theme.occasion
            try:
                picture = self._new_picture(theme, have[name] + misses[name], stored)
            except PaintingsUsedUpError:
                stopped = Stopped.BUDGET
                break
            except _CannotGoOnError as exc:
                log.warning("background library: no more pictures tonight: %s", exc)
                painted, stopped = painted + 1, Stopped.FAILED
                break
            painted += 1
            if picture is None:
                misses[name] += 1
            else:
                stored.append(picture)
                have[name] += 1
                kept += 1
        log.info("background library: painted=%d kept=%d stopped=%s", painted, kept, stopped)
        return FillReport(painted, kept, stopped)

    def _look_again(self) -> Stopped | None:
        """Ask about the pictures that were asked about less than today; None when all are done."""
        with self._units() as uow:
            older = LibraryRepository(uow.session).to_look_at_again()
        for file_id, key in older:
            if stopped := self._reason_to_stop():
                return stopped
            data = self._storage.get(key)
            unwanted = shows_unwanted(self._ai_router, data) if data else True
            if unwanted is None:
                log.warning("background library: nobody could look at an older picture again")
                return Stopped.FAILED
            with self._units() as uow:
                LibraryRepository(uow.session).looked_at(file_id, taken_out=datetime.now(UTC) if unwanted else None)
                uow.commit()
        return None

    def _reason_to_stop(self) -> Stopped | None:
        if not may_start(SystemJobKind.LIBRARY_FILL, datetime.now(UTC)):
            return Stopped.TIME
        with self._units() as uow:
            if JobQueue(uow.session).person_waits():
                return Stopped.PERSON
        left = self._settings.ai.cloudflare_daily_budget - self._ai_router.used_today(CopySource.CLOUDFLARE)
        return Stopped.BUDGET if left <= RESERVE else None

    def _new_picture(self, theme: Theme, turn: int, stored: list[LibraryBackground]) -> LibraryBackground | None:
        """Paint, look and store; None when the picture cannot be kept."""
        limit = max(0, self._settings.ai.cloudflare_daily_paintings - RESERVE)
        try:
            data = paint(self._units, self._settings, library_prompt(theme, turn), limit)
            info = inspect_image(data)
        except (AiBackgroundError, ImageRejected) as exc:
            raise _CannotGoOnError(str(exc)) from exc
        facts = picture_facts(data)
        if not is_as_asked(facts, dark=theme.dark, families=theme.families):
            return None
        if any(alike(facts.fingerprint, one.fingerprint) for one in stored):
            return None
        unwanted = shows_unwanted(self._ai_router, data)
        if unwanted is None:
            raise _CannotGoOnError("nobody could say whether the picture is an empty background")
        if unwanted:
            return None
        image = replace(self._files.save(data, info, FileKind.BACKGROUND), kind=FileKind.BACKGROUND_LIBRARY)
        picture = LibraryBackground(
            look=theme.look,
            occasion=theme.occasion,
            dark=theme.dark,
            families=sorted(theme.families),
            tags=list(library_tags(theme, turn)),
            fingerprint=facts.fingerprint,
        )
        with self._units() as uow:
            LibraryRepository(uow.session).store(asdict(image), picture)
            uow.session.flush()
            uow.session.expunge(picture)
            uow.commit()
        return picture


def _neediest(
    have: Counter[tuple[str | None, str | None]], misses: Counter[tuple[str | None, str | None]]
) -> Theme | None:
    """The theme with the fewest pictures and tries, the first of equals; None when none needs or can have more."""
    names = {(one.look, one.occasion): one for one in themes()}
    open_ones = [name for name in names if have[name] < PER_THEME and misses[name] < MISSES]
    return names[min(open_ones, key=lambda name: have[name] + misses[name])] if open_ones else None


def with_library_fill(fill: LibraryFill, otherwise: Handler) -> Handler:
    """A job handler that fills the library for its own kind and gives every other job to otherwise."""

    def handle(job: ClaimedJob) -> dict[str, Any]:
        if job.kind == SystemJobKind.LIBRARY_FILL:
            return asdict(fill.run())
        return otherwise(job)

    return handle
