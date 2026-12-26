"""A person and their workspaces, read or erased as a whole (their backup, and deleting the account)."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.db.models import (
    ActivityEvent,
    Ad,
    AdminFactor,
    AiUsage,
    AuditEvent,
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
from app.domain.events import SubjectType
from app.repositories.catalogue import ad_details, brand_details, product_details
from app.repositories.files import FileRepository
from app.repositories.unused_files import ads_naming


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
        ads = self.session.scalars(
            select(Ad).options(*ad_details(picture=True)).where(Ad.workspace_id.in_(workspace_ids)).order_by(Ad.id)
        )
        return OwnedRows(user, list(brands), list(products), list(ads))

    def erase(self, user: User, workspace_ids: Sequence[int]) -> None:
        """Delete the account and these workspaces; activity lines stay but no longer point at the person.

        The versions of an ad, with their pictures, texts and approvals, go with the ad.
        """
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
        for table in (Notification, IssueReport, Job, AiUsage, OneTimeCode, UserSession, AdminFactor, UserCredential):
            session.execute(delete(table).where(table.user_id == user_id))
        session.execute(delete(PendingSignup).where(PendingSignup.email == email))
        about_them = AuditEvent.subject_type == SubjectType.USER, AuditEvent.subject_public_id == user.public_id
        session.execute(update(AuditEvent).where(*about_them).values(subject_type=None, subject_public_id=None))
        session.execute(update(AuditEvent).where(AuditEvent.actor_user_id == user_id).values(actor_user_id=None))
        # TODO(P3-11): the old log goes; until then it must not name them either.
        session.execute(update(ActivityEvent).where(ActivityEvent.user_id == user_id).values(user_id=None))
        session.execute(update(ActivityEvent).where(ActivityEvent.actor_id == user_id).values(actor_id=None))
        session.expire_all()  # the statements above bypassed the loaded objects
        session.delete(session.get_one(User, user_id))

    def picture_in_use(self, key: str) -> bool:
        """Whether any row still points at this stored file (the same picture is shared by its hash)."""
        uses = select(File.id).where(File.storage_key == key)
        return self.session.scalar(uses.union_all(*ads_naming(key)).limit(1)) is not None
