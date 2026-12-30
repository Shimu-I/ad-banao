"""Who may do what in a workspace: the tenant that owns brands, products and ads (ADR 0010, ADR 0026)."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.domain.catalog import WorkspaceRole

MAY_CHANGE = frozenset({WorkspaceRole.OWNER, WorkspaceRole.EDITOR})
"""The roles that may change a workspace's content. A viewer only reads."""


@dataclass(frozen=True)
class WorkspaceContext:
    """The workspace a request works in, and the role of the person asking."""

    workspace_id: int
    public_id: UUID
    role: WorkspaceRole

    @property
    def may_change(self) -> bool:
        """Whether the person may change brands, products and ads here."""
        return self.role in MAY_CHANGE


def named(memberships: Sequence[WorkspaceContext], public_id: str) -> WorkspaceContext | None:
    """The membership whose workspace has this public id; None for a text that is no id at all, too."""
    try:
        wanted = UUID(public_id)
    except ValueError:
        return None
    return next((membership for membership in memberships if membership.public_id == wanted), None)
