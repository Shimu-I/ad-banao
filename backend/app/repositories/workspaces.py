"""Workspaces and who belongs to them."""

import secrets

from sqlalchemy import Subquery, func, select
from sqlalchemy.orm import Session

from app.db.models import User, Workspace, WorkspaceMember
from app.domain.catalog import WorkspaceRole
from app.domain.workspaces import WorkspaceContext
from app.repositories.base import Repository


def first_owners() -> Subquery:
    """The owner of every workspace, as `workspace_id` and `user_id`; of several, the oldest account."""
    return (
        select(WorkspaceMember.workspace_id, func.min(WorkspaceMember.user_id).label("user_id"))
        .where(WorkspaceMember.role == WorkspaceRole.OWNER)
        .group_by(WorkspaceMember.workspace_id)
        .subquery()
    )


class WorkspaceRepository(Repository[Workspace]):
    """The workspaces a person belongs to; everything here starts from the person, never from an id they sent."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        super().__init__(session, Workspace)

    def memberships(self, user_id: int) -> list[WorkspaceContext]:
        """The workspaces the person can work in, oldest first; archived ones are left out."""
        rows = self.session.execute(
            select(Workspace.id, Workspace.public_id, WorkspaceMember.role)
            .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
            .where(WorkspaceMember.user_id == user_id, Workspace.archived_at.is_(None))
            .order_by(Workspace.id)
        )
        return [WorkspaceContext(row.id, row.public_id, WorkspaceRole(row.role)) for row in rows]

    def own(self, user_id: int) -> WorkspaceContext:
        """The first workspace the person owns; it is opened now when there is none. The caller commits."""
        if (found := self._first_owned(user_id)) is not None:
            return found
        # Two first requests at the same moment must not open two workspaces: the second waits here, then finds it.
        user = self.session.scalars(select(User).where(User.id == user_id).with_for_update(key_share=True)).one()
        return self._first_owned(user_id) or self.open(user)

    def open(self, user: User) -> WorkspaceContext:
        """Make a workspace owned by this person, named after their business. The caller commits."""
        workspace = self.add(
            Workspace(
                name=user.business_name or user.display_name,
                slug=secrets.token_hex(6),
                phone=user.phone,
                default_locale=user.language,
                created_by=user.id,
            )
        )
        self.session.flush()
        role = WorkspaceRole.OWNER
        self.session.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=role))
        self.session.flush()
        return WorkspaceContext(workspace.id, workspace.public_id, role)

    def owned_ids(self, user_id: int) -> list[int]:
        """Every workspace the person owns, archived ones included."""
        return list(
            self.session.scalars(
                select(WorkspaceMember.workspace_id)
                .where(WorkspaceMember.user_id == user_id, WorkspaceMember.role == WorkspaceRole.OWNER)
                .order_by(WorkspaceMember.workspace_id)
            )
        )

    def any_shared(self, workspace_ids: list[int]) -> bool:
        """Whether somebody else belongs to one of these workspaces."""
        stmt = (
            select(WorkspaceMember.workspace_id)
            .where(WorkspaceMember.workspace_id.in_(workspace_ids))
            .group_by(WorkspaceMember.workspace_id)
            .having(func.count() > 1)
            .limit(1)
        )
        return self.session.scalar(stmt) is not None

    def _first_owned(self, user_id: int) -> WorkspaceContext | None:
        return next((one for one in self.memberships(user_id) if one.role == WorkspaceRole.OWNER), None)
