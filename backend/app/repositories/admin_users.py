"""The admin console's view of accounts: each one with its activity and content counts, and what it has made."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, Row, Select, Subquery, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import ActivityEvent, Ad, Brand, Product, User, UserSession
from app.domain import events
from app.domain.catalog import AccountStatus, Language, Role
from app.repositories.catalogue import ad_details, brand_details, product_details

SORT_COLUMNS = ("joined", "last_active", "name", "email", "sign_ins", "brands", "products", "ads")
"""What the user list can be sorted by."""


@dataclass(frozen=True)
class UserFilter:
    """Which accounts to read; a value outside the known ones ("all") does not filter."""

    text: str | None = None
    status: str | None = None
    role: str | None = None
    language: str | None = None


@dataclass(frozen=True)
class AccountRow:
    """An account with its counts."""

    user: User
    sign_ins: int
    last_active: datetime | None
    brands: int
    products: int
    ads: int


@dataclass(frozen=True)
class MadeByUser:
    """The newest things an account made (products and ads with their parent's name) and how many there are."""

    brands: list[Brand]
    products: list[tuple[Product, str]]
    ads: list[tuple[Ad, str]]
    brand_total: int
    product_total: int
    ad_total: int


class AdminUserRepository:
    """Accounts across every owner; only admin use cases may use it."""

    def __init__(self, session: Session) -> None:
        """Bind to the unit of work's session."""
        self.session = session

    def find(self, user_id: int) -> AccountRow | None:
        """One account with its counts, or None."""
        stmt, _ = _accounts()
        row = self.session.execute(stmt.where(User.id == user_id)).first()
        return None if row is None else _account_row(row)

    def count(self, wanted: UserFilter) -> int:
        """How many accounts match."""
        stmt = select(func.count(User.id)).where(*_conditions(wanted))
        return self.session.scalar(stmt) or 0

    def page(self, wanted: UserFilter, *, sort: str, descending: bool, limit: int, offset: int) -> list[AccountRow]:
        """One slice of the matching accounts, sorted by one of SORT_COLUMNS, then by newest id."""
        stmt, columns = _accounts()
        column = columns[sort]
        order = column.desc() if descending else column.asc()
        stmt = stmt.where(*_conditions(wanted))
        stmt = stmt.order_by(order.nulls_last() if sort == "last_active" else order, User.id.desc())
        return [_account_row(row) for row in self.session.execute(stmt.limit(limit).offset(offset))]

    def oldest_first(self, wanted: UserFilter, limit: int) -> list[AccountRow]:
        """The matching accounts in the order they joined, for the CSV download."""
        stmt, _ = _accounts()
        rows = self.session.execute(stmt.where(*_conditions(wanted)).order_by(User.id).limit(limit))
        return [_account_row(row) for row in rows]

    def open_sessions(self, user_id: int, now: datetime) -> int:
        """How many browsers the account is signed in on."""
        stmt = select(func.count(UserSession.id)).where(UserSession.user_id == user_id, UserSession.expires_at > now)
        return self.session.scalar(stmt) or 0

    def made_by(self, user_id: int, limit: int) -> MadeByUser:
        """The account's brands, products and ads, newest first, up to limit of each."""
        owned = Brand.user_id == user_id
        brands = select(Brand).options(*brand_details()).where(owned).order_by(Brand.created_at.desc(), Brand.id.desc())
        products = (
            select(Product, Brand.name)
            .options(*product_details())
            .join(Brand, Product.brand_id == Brand.id)
            .where(owned)
            .order_by(Product.created_at.desc(), Product.id.desc())
        )
        ads = (
            select(Ad, Product.name)
            .options(*ad_details(picture=True))
            .join(Product, Ad.product_id == Product.id)
            .join(Brand, Product.brand_id == Brand.id)
            .where(owned)
            .order_by(Ad.updated_at.desc(), Ad.id.desc())
        )
        brand_count = select(func.count(Brand.id)).where(owned)
        product_count = select(func.count(Product.id)).join(Brand, Product.brand_id == Brand.id).where(owned)
        ad_count = (
            select(func.count(Ad.id))
            .join(Product, Ad.product_id == Product.id)
            .join(Brand, Product.brand_id == Brand.id)
            .where(owned)
        )
        return MadeByUser(
            brands=list(self.session.scalars(brands.limit(limit))),
            products=[(product, brand_name) for product, brand_name in self.session.execute(products.limit(limit))],
            ads=[(ad, product_name) for ad, product_name in self.session.execute(ads.limit(limit))],
            brand_total=self.session.scalar(brand_count) or 0,
            product_total=self.session.scalar(product_count) or 0,
            ad_total=self.session.scalar(ad_count) or 0,
        )


def _sign_ins() -> Subquery:
    return (
        select(ActivityEvent.user_id.label("uid"), func.count(ActivityEvent.id).label("n"))
        .where(ActivityEvent.event_type == events.LOGIN)
        .group_by(ActivityEvent.user_id)
        .subquery()
    )


def _last_active() -> Subquery:
    return (
        select(ActivityEvent.user_id.label("uid"), func.max(ActivityEvent.created_at).label("t"))
        .where(ActivityEvent.event_type.in_(events.USER_ACTIVITY))
        .group_by(ActivityEvent.user_id)
        .subquery()
    )


def _brands() -> Subquery:
    return select(Brand.user_id.label("uid"), func.count(Brand.id).label("n")).group_by(Brand.user_id).subquery()


def _products() -> Subquery:
    return (
        select(Brand.user_id.label("uid"), func.count(Product.id).label("n"))
        .join(Product, Product.brand_id == Brand.id)
        .group_by(Brand.user_id)
        .subquery()
    )


def _ads() -> Subquery:
    return (
        select(Brand.user_id.label("uid"), func.count(Ad.id).label("n"))
        .join(Product, Product.brand_id == Brand.id)
        .join(Ad, Ad.product_id == Product.id)
        .group_by(Brand.user_id)
        .subquery()
    )


def _accounts() -> tuple[Select[Any], dict[str, ColumnElement[Any]]]:
    """Every account with its counts, and the expression behind each of SORT_COLUMNS."""
    sign_ins, last_active, brands, products, ads = _sign_ins(), _last_active(), _brands(), _products(), _ads()
    counts: dict[str, ColumnElement[Any]] = {
        "sign_ins": func.coalesce(sign_ins.c.n, 0),
        "last_active": last_active.c.t,
        "brands": func.coalesce(brands.c.n, 0),
        "products": func.coalesce(products.c.n, 0),
        "ads": func.coalesce(ads.c.n, 0),
    }
    stmt = select(User, *(column.label(name) for name, column in counts.items()))
    for counted in (sign_ins, last_active, brands, products, ads):
        stmt = stmt.outerjoin(counted, counted.c.uid == User.id)
    account: dict[str, ColumnElement[Any]] = {
        "joined": User.created_at.expression,
        "name": func.lower(User.display_name),
        "email": User.email.expression,
    }
    return stmt, account | counts


def _account_row(row: Row[Any]) -> AccountRow:
    user, sign_ins, last_active, brands, products, ads = tuple(row)
    return AccountRow(user, int(sign_ins), last_active, int(brands), int(products), int(ads))


def _conditions(wanted: UserFilter) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    text = (wanted.text or "").strip()
    if text:
        like = _like(text)
        names = (User.email, User.display_name, func.coalesce(User.business_name, ""))
        conditions.append(or_(*(func.lower(name).like(like, escape="\\") for name in names)))
    if wanted.status in AccountStatus:
        conditions.append(User.status == wanted.status)
    if wanted.role in (Role.USER, Role.ADMIN):
        conditions.append(User.role == wanted.role)
    if wanted.language in Language:
        conditions.append(User.language == wanted.language)
    return conditions


def _like(text: str) -> str:
    """A LIKE pattern that finds the text itself: % and _ typed by the admin are ordinary characters."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped.lower()}%"
