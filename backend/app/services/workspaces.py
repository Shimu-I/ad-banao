"""WorkspaceService: which workspace a request works in, and whether its sender may change things there.

This is the only place that checks membership and role (ADR 0010). Everything after it is scoped by the workspace id.
"""

from collections.abc import Callable

from app.core.errors import BadRequestError, ForbiddenError, NotFoundError
from app.domain import workspaces
from app.domain.workspaces import WorkspaceContext
from app.repositories import WorkspaceRepository
from app.services.uow import UnitOfWork


class WorkspaceService:
    """Finds the workspace of one request.

    Args:
        units: Opens a unit of work.
    """

    def __init__(self, units: Callable[[], UnitOfWork]) -> None:
        """Keep the request's resources."""
        self._units = units

    def enter(self, user_id: int, wanted: str | None, *, change: bool) -> WorkspaceContext:
        """The workspace the request names, or the person's only one.

        Args:
            user_id: The signed-in person.
            wanted: The public id the request sent, if any.
            change: Whether the request may change something.

        Raises:
            NotFoundError: They do not belong to the named workspace, or it does not exist: both look the same.
            BadRequestError: They belong to several workspaces and the request names none.
            ForbiddenError: Their role there only allows reading.
        """
        with self._units() as uow:
            repository = WorkspaceRepository(uow.session)
            memberships = repository.memberships(user_id)
            if not memberships:  # an account made by an older version, by a script or from the server settings
                memberships = [repository.own(user_id)]
                uow.commit()
        found = _pick(memberships, wanted)
        if change and not found.may_change:
            raise ForbiddenError("You can look at this workspace, but not change it.")
        return found


def _pick(memberships: list[WorkspaceContext], wanted: str | None) -> WorkspaceContext:
    if wanted is not None:
        found = workspaces.named(memberships, wanted)
        if found is None:
            raise NotFoundError("Workspace not found")
        return found
    if len(memberships) > 1:
        raise BadRequestError(
            "You belong to several workspaces. Name one in the X-Workspace header.", code="workspace_required"
        )
    return memberships[0]


def scope(uow: UnitOfWork, user_id: int) -> int:
    """The workspace a use case works in: the one the request was let into.

    Without one (a job queued before P3-03, a call from a script) it is the workspace the person owns, never another.
    """
    if uow.workspace_id is not None:
        return uow.workspace_id
    return WorkspaceRepository(uow.session).own(user_id).workspace_id
