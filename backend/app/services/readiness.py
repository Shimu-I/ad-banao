"""Can the app serve requests now? Asked by monitors through /health/ready and /health/db."""

import logging
from collections.abc import Callable

from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import UnavailableError
from app.domain.sentences import say
from app.rendering.render import shapes_complex_text
from app.repositories import HealthRepository
from app.schemas.health import PartState, ReadinessChecks
from app.services.uow import UnitOfWork
from app.storage import Storage, StorageUnavailableError

log = logging.getLogger(__name__)


class ReadinessService:
    """Checks the database, the file storage and text shaping, each on its own.

    Args:
        units: Opens a unit of work on the request's session.
        storage: Where this app keeps uploaded files.
        shaping_required: Whether missing Raqm makes the app not ready. Production draws Bangla ads for sellers.
    """

    def __init__(self, units: Callable[[], UnitOfWork], storage: Storage, *, shaping_required: bool) -> None:
        """Keep what is checked."""
        self._units = units
        self._storage = storage
        self._shaping_required = shaping_required

    def require_database(self) -> None:
        """Raise UnavailableError, without connection details, when the database does not answer."""
        if not self._database_answers():
            raise UnavailableError(say("server.database_down"))

    def require_ready(self) -> ReadinessChecks:
        """The state of every part; raises UnavailableError naming the states when a needed part is down."""
        checks = ReadinessChecks(
            database="ok" if self._database_answers() else "down",
            storage="ok" if self._storage_answers() else "down",
            text_shaping=self._text_shaping(),
        )
        states = checks.model_dump()
        if "down" in states.values():
            raise UnavailableError(say("server.not_ready"), code="not_ready", details={"checks": states})
        return checks

    def _text_shaping(self) -> PartState:
        if shapes_complex_text():
            return "ok"
        return "down" if self._shaping_required else "missing"

    def _database_answers(self) -> bool:
        try:
            with self._units() as uow:
                HealthRepository(uow.session).ping()
        except SQLAlchemyError as exc:
            log.warning("readiness: the database does not answer (%s)", type(exc).__name__)
            return False
        return True

    def _storage_answers(self) -> bool:
        try:
            self._storage.check()
        except StorageUnavailableError as exc:
            log.warning("readiness: %s", exc)
            return False
        return True
