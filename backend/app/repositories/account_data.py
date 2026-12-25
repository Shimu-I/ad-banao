"""A person and their workspaces, read or erased as a whole (their backup, and deleting the account)."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import String, cast, delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.db.models import (
    ActivityEvent,
    Ad,
    AdminFactor,
    Brand,
    File,
    IssueReport,
    Job,
    Notification,
    OneTimeCode,
    PendingSignup,
    Product,
    User,
    UserCredential,
    UserSession,
    VerificationCheck,
    VerificationReport,
    Workspace,
    WorkspaceMember,
)
from app.domain.catalog import WorkspaceRole
from app.repositories.catalogue import brand_details, product_details
from app.repositories.files import FileRepository


@dataclass(frozen=True)
class OwnedRows:
    """One person's account with all the brands, products and ads, archived ones included, in creation order."""

    user: User
    brands: list[Brand]
    products: list[Product]
    ads: list[Ad]


class AccountDataRepository:
    """Reads and deletes across every table that holds something of one person."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        self.session = session

    def owned_by(self, user: User, workspace_ids: Sequence[int]) -> OwnedRows:
        """The person, with everything in these workspaces, in one statement for each table."""
        brands = self.session.scalars(
            select(Brand).options(*brand_details()).where(Brand.workspace_id.in_(workspace_ids)).order_by(Brand.id)
        )
        products = self.session.scalars(
            select(Product)
            .options(*product_details())
            .where(Product.workspace_id.in_(workspace_ids))
            .order_by(Product.id)
        )
        ads = self.session.scalars(select(Ad).where(Ad.workspace_id.in_(workspace_ids)).order_by(Ad.id))
        return OwnedRows(user, list(brands), list(products), list(ads))

    def erase(self, user: User, workspace_ids: Sequence[int]) -> None:
        """Delete the account and these workspaces; activity lines stay but no longer point at the person."""
        session, user_id, email = self.session, user.id, user.email
        ad_ids = select(Ad.id).where(Ad.workspace_id.in_(workspace_ids))
        report_ids = select(VerificationReport.id).where(VerificationReport.ad_id.in_(ad_ids))
        session.execute(delete(VerificationCheck).where(VerificationCheck.report_id.in_(report_ids)))
        session.execute(delete(VerificationReport).where(VerificationReport.ad_id.in_(ad_ids)))
        for model in (Ad, Product, Brand):
            session.execute(delete(model).where(model.workspace_id.in_(workspace_ids)))
        FileRepository(session).erase(user_id, workspace_ids)
        session.execute(delete(Workspace).where(Workspace.id.in_(workspace_ids)))
        # What they made in other people's workspaces stays there, under an owner of that workspace.
        owner = (
            select(func.min(WorkspaceMember.user_id))
            .where(
                WorkspaceMember.workspace_id == Brand.workspace_id,
                WorkspaceMember.role == WorkspaceRole.OWNER,
                WorkspaceMember.user_id != user_id,
            )
            .scalar_subquery()
        )
        session.execute(update(Brand).where(Brand.user_id == user_id).values(user_id=owner))
        for table in (Notification, IssueReport, Job, OneTimeCode, UserSession, AdminFactor, UserCredential):
            session.execute(delete(table).where(table.user_id == user_id))
        session.execute(delete(PendingSignup).where(PendingSignup.email == email))
        session.execute(update(ActivityEvent).where(ActivityEvent.user_id == user_id).values(user_id=None))
        session.execute(update(ActivityEvent).where(ActivityEvent.actor_id == user_id).values(actor_id=None))
        session.expire_all()  # the statements above bypassed the loaded objects
        session.delete(session.get_one(User, user_id))

    def picture_in_use(self, key: str) -> bool:
        """Whether any row still points at this stored file (the same picture is shared by its hash)."""
        uses = select(File.id).where(File.storage_key == key)
        # TODO(P3-07): ads name their pictures by key, and code before P3-05 made them without a row in files.
        ads = select(Ad.id).where(or_(Ad.rendered_image_path == key, cast(Ad.scene, String).like(f"%{key}%")))
        return self.session.scalar(uses.union_all(ads).limit(1)) is not None
