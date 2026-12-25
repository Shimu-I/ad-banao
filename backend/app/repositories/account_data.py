"""Everything one person owns, read or erased as a whole (their backup, and deleting the account)."""

from dataclasses import dataclass

from sqlalchemy import String, cast, delete, or_, select, update
from sqlalchemy.orm import Session

from app.db.models import (
    ActivityEvent,
    Ad,
    AdminFactor,
    Brand,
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
)


@dataclass(frozen=True)
class OwnedRows:
    """One person's account with all their brands, products and ads, archived ones included, in creation order."""

    user: User
    brands: list[Brand]
    products: list[Product]
    ads: list[Ad]


class AccountDataRepository:
    """Reads and deletes across every table that holds something of one person."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        self.session = session

    def owned_by(self, user: User) -> OwnedRows:
        """What this person has made, in three statements."""
        brands = self.session.scalars(select(Brand).where(Brand.user_id == user.id).order_by(Brand.id))
        products = self.session.scalars(
            select(Product).join(Product.brand).where(Brand.user_id == user.id).order_by(Product.id)
        )
        ads = self.session.scalars(
            select(Ad).join(Ad.product).join(Product.brand).where(Brand.user_id == user.id).order_by(Ad.id)
        )
        return OwnedRows(user, list(brands), list(products), list(ads))

    def erase(self, owned: OwnedRows) -> None:
        """Delete the account and everything in it; activity lines stay but no longer point at the person."""
        session, user_id, email = self.session, owned.user.id, owned.user.email
        ad_ids = [ad.id for ad in owned.ads]
        report_ids = select(VerificationReport.id).where(VerificationReport.ad_id.in_(ad_ids))
        session.execute(delete(VerificationCheck).where(VerificationCheck.report_id.in_(report_ids)))
        session.execute(delete(VerificationReport).where(VerificationReport.ad_id.in_(ad_ids)))
        session.execute(delete(Ad).where(Ad.id.in_(ad_ids)))
        session.execute(delete(Product).where(Product.id.in_([product.id for product in owned.products])))
        session.execute(delete(Brand).where(Brand.id.in_([brand.id for brand in owned.brands])))
        for table in (Notification, IssueReport, Job, OneTimeCode, UserSession, AdminFactor, UserCredential):
            session.execute(delete(table).where(table.user_id == user_id))
        session.execute(delete(PendingSignup).where(PendingSignup.email == email))
        session.execute(update(ActivityEvent).where(ActivityEvent.user_id == user_id).values(user_id=None))
        session.execute(update(ActivityEvent).where(ActivityEvent.actor_id == user_id).values(actor_id=None))
        session.expire_all()  # the statements above bypassed the loaded objects
        session.delete(session.get_one(User, user_id))

    def picture_in_use(self, key: str) -> bool:
        """Whether any row still points at this stored file (the same picture is shared by its hash)."""
        uses = select(User.id).where(User.avatar_path == key)
        others = (
            select(Brand.id).where(Brand.logo_path == key),
            select(Product.id).where(Product.image_path == key),
            select(Ad.id).where(or_(Ad.rendered_image_path == key, cast(Ad.scene, String).like(f"%{key}%"))),
        )
        return self.session.scalar(uses.union_all(*others).limit(1)) is not None
