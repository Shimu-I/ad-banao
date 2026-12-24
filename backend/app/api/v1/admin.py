"""Admin console: numbers, users, activity log, controls and CSV downloads.

Every route needs an active admin (`require_admin`). Nothing here returns password hashes or
session tokens. Days are UTC days. Every control an admin uses is written to the activity log.
"""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Literal, overload

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import ColumnElement, Select, Subquery, delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.api.v1.common import PathId, QueryId, binary_route
from app.api.v1.deps import FileStorage, require_admin
from app.db import activity
from app.db.models import ActivityEvent, Ad, Brand, IssueReport, Product, User, UserSession
from app.db.session import get_db
from app.domain import events
from app.domain.admin_stats import RangeError, fill_days, pct_change, previous_range, resolve_range
from app.domain.catalog import Language, Role
from app.domain.csv_export import to_csv
from app.domain.roles import (
    is_demo_email,
    role_change_problem,
    status_change_problem,
)
from app.schemas.admin import (
    ActivityLevels,
    AdminUserContent,
    AdminUserDetail,
    AdminUserRow,
    AdminUserUpdate,
    Analytics,
    ContentAd,
    ContentBrand,
    ContentProduct,
    Creator,
    DayCount,
    EventPage,
    EventRead,
    HourCount,
    Overview,
    Stat,
    TopUser,
    UsageCount,
    UserBrief,
    UserPage,
)
from app.schemas.notifications import NotificationSend, NotificationSent, SentNotification
from app.schemas.reports import AdminReport, AdminReportList, ReportResolve
from app.services import notifications as notes

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])

EXPORT_LIMIT = 50_000
PER_PAGE_CHOICES = (10, 25, 50, 100)
FEATURES = events.FEATURES
POWER_ACTIONS = 10  # actions in the period that make an account a "power user"


# ---------- helpers ----------


@overload
def _brief(u: User) -> UserBrief: ...
@overload
def _brief(u: User | None) -> UserBrief | None: ...
def _brief(u: User | None) -> UserBrief | None:
    if u is None:
        return None
    return UserBrief(id=u.id, display_name=u.display_name, email=u.email, is_demo=is_demo_email(u.email))


def _event(e: ActivityEvent) -> EventRead:
    return EventRead(
        id=e.id,
        created_at=_utc(e.created_at),
        event_type=e.event_type,
        detail=e.detail,
        user=_brief(e.user),
        actor=_brief(e.actor),
    )


def _bounds(d_start: date, d_end: date) -> tuple[datetime, datetime]:
    """[start, end) as UTC datetimes covering whole days."""
    return (
        datetime.combine(d_start, time.min, tzinfo=UTC),
        datetime.combine(d_end + timedelta(days=1), time.min, tzinfo=UTC),
    )


def _range(period: str, start: date | None, end: date | None) -> tuple[date, date]:
    try:
        return resolve_range(period, datetime.now(UTC).date(), start, end)
    except RangeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@overload
def _utc(value: datetime) -> datetime: ...
@overload
def _utc(value: datetime | None) -> datetime | None: ...
def _utc(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:  # SQLite returns naive datetimes (UTC)
        return value.replace(tzinfo=UTC)
    return value


def _as_day(value: datetime) -> date:
    return _utc(value).astimezone(UTC).date()


def _stat(cur: int, prev: int) -> Stat:
    return Stat(value=cur, previous=prev, change_pct=pct_change(cur, prev))


def _count(db: Session, stmt: Select[Any]) -> int:
    return int(db.scalar(stmt) or 0)


def _active_admins(db: Session) -> int:
    return _count(
        db,
        select(func.count(User.id)).where(User.role == Role.ADMIN, User.is_active.is_(True)),
    )


def _get_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _signins_sq() -> Subquery:
    return (
        select(ActivityEvent.user_id.label("uid"), func.count(ActivityEvent.id).label("n"))
        .where(ActivityEvent.event_type == events.LOGIN)
        .group_by(ActivityEvent.user_id)
        .subquery()
    )


def _last_active_sq() -> Subquery:
    return (
        select(ActivityEvent.user_id.label("uid"), func.max(ActivityEvent.created_at).label("t"))
        .where(ActivityEvent.event_type.in_(events.USER_ACTIVITY))
        .group_by(ActivityEvent.user_id)
        .subquery()
    )


def _brands_sq() -> Subquery:
    return select(Brand.user_id.label("uid"), func.count(Brand.id).label("n")).group_by(Brand.user_id).subquery()


def _products_sq() -> Subquery:
    return (
        select(Brand.user_id.label("uid"), func.count(Product.id).label("n"))
        .join(Product, Product.brand_id == Brand.id)
        .group_by(Brand.user_id)
        .subquery()
    )


def _ads_sq() -> Subquery:
    return (
        select(Brand.user_id.label("uid"), func.count(Ad.id).label("n"))
        .join(Product, Product.brand_id == Brand.id)
        .join(Ad, Ad.product_id == Product.id)
        .group_by(Brand.user_id)
        .subquery()
    )


def _user_rows_query() -> tuple[Select[Any], dict[str, ColumnElement[Any]]]:
    si, la, br, pr, ad = _signins_sq(), _last_active_sq(), _brands_sq(), _products_sq(), _ads_sq()
    cols = {
        "sign_ins": func.coalesce(si.c.n, 0),
        "last_active": la.c.t,
        "brands": func.coalesce(br.c.n, 0),
        "products": func.coalesce(pr.c.n, 0),
        "ads": func.coalesce(ad.c.n, 0),
    }
    stmt = (
        select(
            User,
            cols["sign_ins"].label("sign_ins"),
            cols["last_active"].label("last_active"),
            cols["brands"].label("brands"),
            cols["products"].label("products"),
            cols["ads"].label("ads"),
        )
        .outerjoin(si, si.c.uid == User.id)
        .outerjoin(la, la.c.uid == User.id)
        .outerjoin(br, br.c.uid == User.id)
        .outerjoin(pr, pr.c.uid == User.id)
        .outerjoin(ad, ad.c.uid == User.id)
    )
    return stmt, cols


def _row(
    u: User, sign_ins: int, last_active: datetime | None, brands: int, products: int, ads: int = 0
) -> dict[str, Any]:
    return dict(
        id=u.id,
        display_name=u.display_name,
        email=u.email,
        business_name=u.business_name,
        language=u.language,
        role=u.role,
        is_active=u.is_active,
        is_demo=is_demo_email(u.email),
        created_at=_utc(u.created_at),
        last_active=_utc(last_active),
        sign_ins=int(sign_ins or 0),
        brands=int(brands or 0),
        products=int(products or 0),
        ads=int(ads or 0),
        suspended_at=_utc(u.suspended_at),
    )


def _like(q: str) -> str:
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped.lower()}%"


def _filtered_users(
    q: str | None, status: str | None, role: str | None, language: str | None
) -> tuple[Select[Any], dict[str, ColumnElement[Any]]]:
    stmt, cols = _user_rows_query()
    if q and q.strip():
        like = _like(q.strip())
        stmt = stmt.where(
            or_(
                func.lower(User.email).like(like, escape="\\"),
                func.lower(User.display_name).like(like, escape="\\"),
                func.lower(func.coalesce(User.business_name, "")).like(like, escape="\\"),
            )
        )
    if status == "active":
        stmt = stmt.where(User.is_active.is_(True))
    elif status == "suspended":
        stmt = stmt.where(User.is_active.is_(False))
    if role in (Role.USER, Role.ADMIN):
        stmt = stmt.where(User.role == role)
    if language in Language:
        stmt = stmt.where(User.language == language)
    return stmt, cols


def _filtered_events(
    d_start: date | None,
    d_end: date | None,
    group: str | None,
    event_type: str | None,
    user_id: int | None,
) -> Select[ActivityEvent]:
    stmt = select(ActivityEvent)
    if d_start and d_end:
        lo, hi = _bounds(d_start, d_end)
        stmt = stmt.where(ActivityEvent.created_at >= lo, ActivityEvent.created_at < hi)
    if event_type:
        stmt = stmt.where(ActivityEvent.event_type == event_type)
    elif group in events.GROUPS:
        stmt = stmt.where(ActivityEvent.event_type.in_(events.GROUPS[group]))
    if user_id is not None:
        stmt = stmt.where(or_(ActivityEvent.user_id == user_id, ActivityEvent.actor_id == user_id))
    return stmt


# ---------- overview ----------


@router.get("/overview", response_model=Overview)
def overview(
    period: Literal["today", "7d", "30d", "custom"] = "7d",
    start: date | None = None,
    end: date | None = None,
    db: Session = Depends(get_db),
) -> Overview:
    """Return the admin dashboard numbers: users, sign-ups, activity and content counts."""
    d_start, d_end = _range(period, start, end)
    p_start, p_end = previous_range(d_start, d_end)
    lo, hi = _bounds(d_start, d_end)
    plo, phi = _bounds(p_start, p_end)

    def users_until(limit: datetime) -> int:
        return _count(db, select(func.count(User.id)).where(User.created_at < limit))

    def users_between(a: datetime, b: datetime) -> int:
        return _count(db, select(func.count(User.id)).where(User.created_at >= a, User.created_at < b))

    def distinct_active(a: datetime, b: datetime) -> int:
        return _count(
            db,
            select(func.count(func.distinct(ActivityEvent.user_id))).where(
                ActivityEvent.event_type.in_(events.USER_ACTIVITY),
                ActivityEvent.created_at >= a,
                ActivityEvent.created_at < b,
                ActivityEvent.user_id.is_not(None),
            ),
        )

    def logins(a: datetime, b: datetime) -> int:
        return _count(
            db,
            select(func.count(ActivityEvent.id)).where(
                ActivityEvent.event_type == events.LOGIN,
                ActivityEvent.created_at >= a,
                ActivityEvent.created_at < b,
            ),
        )

    def ads(a: datetime, b: datetime) -> int:
        return _count(db, select(func.count(Ad.id)).where(Ad.created_at >= a, Ad.created_at < b))

    signup_days: dict[date, int] = {}
    for (created,) in db.execute(select(User.created_at).where(User.created_at >= lo, User.created_at < hi)):
        d = _as_day(created)
        signup_days[d] = signup_days.get(d, 0) + 1

    active_sets: dict[date, set[int]] = {}
    for uid, created in db.execute(
        select(ActivityEvent.user_id, ActivityEvent.created_at).where(
            ActivityEvent.event_type.in_(events.USER_ACTIVITY),
            ActivityEvent.created_at >= lo,
            ActivityEvent.created_at < hi,
            ActivityEvent.user_id.is_not(None),
        )
    ):
        if uid is not None:  # the query already skips rows without a user
            active_sets.setdefault(_as_day(created), set()).add(uid)

    # Top users: sign-ins and actions in the period, most active first.
    per_user: dict[int, list[int]] = {}
    for uid, etype, n in db.execute(
        select(ActivityEvent.user_id, ActivityEvent.event_type, func.count(ActivityEvent.id))
        .where(
            ActivityEvent.user_id.is_not(None),
            ActivityEvent.created_at >= lo,
            ActivityEvent.created_at < hi,
            ActivityEvent.event_type.in_((events.LOGIN, *events.ACTIONS)),
        )
        .group_by(ActivityEvent.user_id, ActivityEvent.event_type)
    ):
        if uid is None:  # the query already skips rows without a user
            continue
        entry = per_user.setdefault(uid, [0, 0])
        entry[0 if etype == events.LOGIN else 1] += int(n)
    ranked = sorted(per_user.items(), key=lambda kv: (-(kv[1][0] + kv[1][1]), kv[0]))[:5]
    top = []
    for uid, (sign_ins, actions) in ranked:
        u = db.get(User, uid)
        if u is not None:
            top.append(TopUser(user=_brief(u), sign_ins=sign_ins, actions=actions))

    return Overview(
        start=d_start.isoformat(),
        end=d_end.isoformat(),
        total_users=_stat(users_until(hi), users_until(phi)),
        new_signups=_stat(users_between(lo, hi), users_between(plo, phi)),
        active_users=_stat(distinct_active(lo, hi), distinct_active(plo, phi)),
        sign_ins=_stat(logins(lo, hi), logins(plo, phi)),
        ads_created=_stat(ads(lo, hi), ads(plo, phi)),
        signups_per_day=[DayCount(**day) for day in fill_days(d_start, d_end, signup_days)],
        active_per_day=[
            DayCount(**day) for day in fill_days(d_start, d_end, {d: len(s) for d, s in active_sets.items()})
        ],
        top_users=top,
    )


# ---------- analytics ----------


@router.get("/analytics", response_model=Analytics)
def analytics(
    period: Literal["today", "7d", "30d", "custom"] = "30d",
    start: date | None = None,
    end: date | None = None,
    db: Session = Depends(get_db),
) -> Analytics:
    """Platform health for one period: accounts, ad creation, engagement levels and when people use the app."""
    d_start, d_end = _range(period, start, end)
    lo, hi = _bounds(d_start, d_end)
    now = datetime.now(UTC)
    today_lo, _ = _bounds(now.date(), now.date())

    total_users = _count(db, select(func.count(User.id)))
    suspended = _count(db, select(func.count(User.id)).where(User.is_active.is_(False)))
    admins = _count(db, select(func.count(User.id)).where(User.role == Role.ADMIN))
    total_ads = _count(db, select(func.count(Ad.id)))
    ads_in_period = _count(db, select(func.count(Ad.id)).where(Ad.created_at >= lo, Ad.created_at < hi))
    ad_owners = _ads_sq()
    creators = _count(db, select(func.count()).select_from(ad_owners))

    def active_since(a: datetime, b: datetime | None = None) -> set[int]:
        stmt = select(func.distinct(ActivityEvent.user_id)).where(
            ActivityEvent.event_type.in_(events.USER_ACTIVITY),
            ActivityEvent.created_at >= a,
            ActivityEvent.user_id.is_not(None),
        )
        if b is not None:
            stmt = stmt.where(ActivityEvent.created_at < b)
        return {uid for (uid,) in db.execute(stmt) if uid is not None}

    in_period = active_since(lo, hi)
    joined_in_period = {
        uid for (uid,) in db.execute(select(User.id).where(User.created_at >= lo, User.created_at < hi))
    }

    # Activity levels: sign-ins and actions per account in the period.
    per_user: dict[int, list[int]] = {}
    for uid, etype, n in db.execute(
        select(ActivityEvent.user_id, ActivityEvent.event_type, func.count(ActivityEvent.id))
        .where(
            ActivityEvent.user_id.is_not(None),
            ActivityEvent.created_at >= lo,
            ActivityEvent.created_at < hi,
            ActivityEvent.event_type.in_((events.LOGIN, *events.ACTIONS)),
        )
        .group_by(ActivityEvent.user_id, ActivityEvent.event_type)
    ):
        if uid is None:  # the query already skips rows without a user
            continue
        entry = per_user.setdefault(uid, [0, 0])
        entry[0 if etype == events.LOGIN else 1] += int(n)
    power = sum(1 for _, acts in per_user.values() if acts >= POWER_ACTIONS)
    regular = sum(1 for _, acts in per_user.values() if 0 < acts < POWER_ACTIONS)
    signed_in_only = sum(1 for _, acts in per_user.values() if acts == 0)
    inactive = max(0, _count(db, select(func.count(User.id)).where(User.created_at < hi)) - len(per_user))

    ad_days: dict[date, int] = {}
    for (created,) in db.execute(select(Ad.created_at).where(Ad.created_at >= lo, Ad.created_at < hi)):
        d = _as_day(created)
        ad_days[d] = ad_days.get(d, 0) + 1

    feature_counts = dict(
        db.execute(
            select(ActivityEvent.event_type, func.count(ActivityEvent.id))
            .where(
                ActivityEvent.event_type.in_(FEATURES),
                ActivityEvent.created_at >= lo,
                ActivityEvent.created_at < hi,
            )
            .group_by(ActivityEvent.event_type)
        ).all()
    )

    hours = [0] * 24
    for (created,) in db.execute(
        select(ActivityEvent.created_at).where(
            ActivityEvent.event_type.in_(events.USER_ACTIVITY),
            ActivityEvent.created_at >= lo,
            ActivityEvent.created_at < hi,
        )
    ):
        hours[_utc(created).astimezone(UTC).hour] += 1

    top = db.execute(
        select(Brand.user_id, func.count(Ad.id).label("n"))
        .join(Product, Product.brand_id == Brand.id)
        .join(Ad, Ad.product_id == Product.id)
        .where(Ad.created_at >= lo, Ad.created_at < hi)
        .group_by(Brand.user_id)
        .order_by(func.count(Ad.id).desc(), Brand.user_id)
        .limit(5)
    ).all()
    top_creators = []
    for uid, n in top:
        u = db.get(User, uid)
        if u is not None:
            top_creators.append(Creator(user=_brief(u), ads=int(n)))

    return Analytics(
        start=d_start.isoformat(),
        end=d_end.isoformat(),
        total_users=total_users,
        active_accounts=total_users - suspended,
        suspended_accounts=suspended,
        admins=admins,
        total_ads=total_ads,
        ads_in_period=ads_in_period,
        creators=creators,
        users_without_ads=max(0, total_users - creators),
        avg_ads_per_creator=round(total_ads / creators, 1) if creators else 0.0,
        dau=len(active_since(today_lo)),
        wau=len(active_since(today_lo - timedelta(days=6))),
        mau=len(active_since(today_lo - timedelta(days=29))),
        new_active=len(in_period & joined_in_period),
        returning_active=len(in_period - joined_in_period),
        levels=ActivityLevels(power=power, regular=regular, signed_in_only=signed_in_only, inactive=inactive),
        ads_per_day=[DayCount(**day) for day in fill_days(d_start, d_end, ad_days)],
        feature_use=[UsageCount(event_type=f, count=int(feature_counts.get(f, 0))) for f in FEATURES],
        by_hour=[HourCount(hour=h, count=c) for h, c in enumerate(hours)],
        top_creators=top_creators,
    )


# ---------- users ----------

_SORTS = {"joined", "last_active", "name", "email", "sign_ins", "brands", "products", "ads"}


@router.get("/users", response_model=UserPage)
def list_users(
    q: str | None = Query(default=None, max_length=100),
    status: Literal["all", "active", "suspended"] = "all",
    role: Literal["all", "user", "admin"] = "all",
    language: Literal["all", "en", "bn"] = "all",
    sort: str = "joined",
    direction: Literal["asc", "desc"] = "desc",
    page: int = Query(default=1, ge=1, le=100_000),
    per_page: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> UserPage:
    """Return one page of users, filtered by search text, role and status."""
    if sort not in _SORTS:
        raise HTTPException(status_code=422, detail="Unknown sort column.")
    stmt, cols = _filtered_users(q, status, role, language)
    total = _count(db, select(func.count()).select_from(stmt.order_by(None).subquery()))

    sort_col = {
        "joined": User.created_at,
        "last_active": cols["last_active"],
        "name": func.lower(User.display_name),
        "email": User.email,
        "sign_ins": cols["sign_ins"],
        "brands": cols["brands"],
        "products": cols["products"],
        "ads": cols["ads"],
    }[sort]
    order = sort_col.asc() if direction == "asc" else sort_col.desc()
    stmt = stmt.order_by(order.nulls_last() if sort == "last_active" else order, User.id.desc())
    rows = db.execute(stmt.limit(per_page).offset((page - 1) * per_page)).all()
    return UserPage(items=[AdminUserRow(**_row(*r)) for r in rows], total=total, page=page, per_page=per_page)


@router.get("/users/{user_id}", response_model=AdminUserDetail)
def user_detail(user_id: PathId, db: Session = Depends(get_db)) -> AdminUserDetail:
    """Return one user's details, counts and recent activity."""
    stmt, _ = _user_rows_query()
    row = db.execute(stmt.where(User.id == user_id)).first()
    if row is None:
        raise HTTPException(status_code=404, detail="User not found")
    user = row[0]
    recent = db.scalars(
        select(ActivityEvent)
        .where(
            or_(ActivityEvent.user_id == user_id, ActivityEvent.actor_id == user_id),
        )
        .order_by(ActivityEvent.created_at.desc(), ActivityEvent.id.desc())
        .limit(20)
    ).all()
    sessions = _count(
        db,
        select(func.count(UserSession.id)).where(
            UserSession.user_id == user_id, UserSession.expires_at > datetime.now(UTC)
        ),
    )
    usage = db.execute(
        select(ActivityEvent.event_type, func.count(ActivityEvent.id))
        .where(ActivityEvent.user_id == user_id, ActivityEvent.event_type.in_(FEATURES))
        .group_by(ActivityEvent.event_type)
    ).all()
    return AdminUserDetail(
        **_row(*row),
        phone=user.phone,
        open_sessions=sessions,
        has_secret_word=bool(user.admin_secret_hash),
        suspended_reason=user.suspended_reason,
        usage=[UsageCount(event_type=et, count=int(n)) for et, n in sorted(usage, key=lambda r: (-int(r[1]), r[0]))],
        recent_events=[_event(e) for e in recent],
    )


CONTENT_LIMIT = 100


@router.get("/users/{user_id}/content", response_model=AdminUserContent)
def user_content(user_id: PathId, db: Session = Depends(get_db)) -> AdminUserContent:
    """What this user has made: brands, products and ads, newest first, up to 100 of each."""
    if db.get(User, user_id) is None:
        raise HTTPException(status_code=404, detail="User not found")
    brands = db.scalars(
        select(Brand)
        .where(Brand.user_id == user_id)
        .order_by(Brand.created_at.desc(), Brand.id.desc())
        .limit(CONTENT_LIMIT)
    ).all()
    products = db.execute(
        select(Product, Brand.name)
        .join(Brand, Product.brand_id == Brand.id)
        .where(Brand.user_id == user_id)
        .order_by(Product.created_at.desc(), Product.id.desc())
        .limit(CONTENT_LIMIT)
    ).all()
    ads = db.execute(
        select(Ad, Product.name)
        .join(Product, Ad.product_id == Product.id)
        .join(Brand, Product.brand_id == Brand.id)
        .where(Brand.user_id == user_id)
        .order_by(Ad.updated_at.desc(), Ad.id.desc())
        .limit(CONTENT_LIMIT)
    ).all()
    owned = Brand.user_id == user_id
    return AdminUserContent(
        brands=[
            ContentBrand(
                id=b.id, name=b.name, is_archived=b.is_archived, has_logo=bool(b.logo_path), created_at=b.created_at
            )
            for b in brands
        ],
        products=[
            ContentProduct(
                id=p.id,
                name=p.name,
                brand_name=brand_name,
                is_archived=p.is_archived,
                has_photo=bool(p.image_path),
                created_at=p.created_at,
            )
            for p, brand_name in products
        ],
        ads=[
            ContentAd(
                id=a.id,
                product_name=product_name,
                headline=a.headline,
                language=a.language,
                status=a.status.value,
                approved=a.approval_is_valid,
                has_picture=bool(a.rendered_image_path),
                created_at=a.created_at,
                updated_at=a.updated_at,
            )
            for a, product_name in ads
        ],
        brand_total=_count(db, select(func.count(Brand.id)).where(owned)),
        product_total=_count(db, select(func.count(Product.id)).join(Brand, Product.brand_id == Brand.id).where(owned)),
        ad_total=_count(
            db,
            select(func.count(Ad.id))
            .join(Product, Ad.product_id == Product.id)
            .join(Brand, Product.brand_id == Brand.id)
            .where(owned),
        ),
    )


@router.get("/ads/{ad_id}/image", **binary_route("image/png", description="One user's ad picture, for an admin."))
def admin_ad_image(ad_id: PathId, storage: FileStorage, db: Session = Depends(get_db)) -> Response:
    """The rendered picture of any user's ad. Reading it is not a download and is not logged as one."""
    ad = db.get(Ad, ad_id)
    png = storage.get(ad.rendered_image_path) if ad is not None and ad.rendered_image_path else None
    if png is None:
        raise HTTPException(status_code=404, detail="The picture of this ad is missing")
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "private, no-store"})


@router.patch("/users/{user_id}", response_model=AdminUserRow)
def update_user(
    user_id: PathId,
    body: AdminUserUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserRow:
    """Change one user's status or role, with the safeguards for self and the last admin."""
    target = _get_user(db, user_id)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if not changes.keys() - {"reason"}:
        raise HTTPException(status_code=422, detail="Nothing to change.")

    admins = _active_admins(db)
    if "role" in changes:
        problem = role_change_problem(
            actor_id=admin.id,
            target_id=target.id,
            target_role=target.role,
            target_active=target.is_active,
            new_role=changes["role"],
            active_admins=admins,
        )
        if problem:
            raise HTTPException(status_code=409, detail=problem)
    if "is_active" in changes:
        problem = status_change_problem(
            actor_id=admin.id,
            target_id=target.id,
            target_role=target.role,
            target_active=target.is_active,
            new_active=changes["is_active"],
            active_admins=admins,
        )
        if problem:
            raise HTTPException(status_code=409, detail=problem)

    if "role" in changes and changes["role"] != target.role:
        activity.record(
            db,
            events.ADMIN_ROLE_CHANGED,
            target.id,
            actor_id=admin.id,
            detail=f"{target.role} -> {changes['role']}",
        )
        target.role = changes["role"]
        if target.role != Role.ADMIN:  # no longer an admin: forget the secret word
            target.admin_secret_hash = None
            db.execute(update(UserSession).where(UserSession.user_id == target.id).values(admin_verified=False))
    if "is_active" in changes and changes["is_active"] != target.is_active:
        target.is_active = changes["is_active"]
        reason = events.clean_detail(changes.get("reason")) if not target.is_active else None
        target.suspended_at = None if target.is_active else datetime.now(UTC)
        target.suspended_reason = reason
        activity.record(
            db,
            events.ADMIN_REACTIVATED if target.is_active else events.ADMIN_SUSPENDED,
            target.id,
            actor_id=admin.id,
            detail=reason,
        )
        # Suspension takes effect at once without deleting sessions: get_current_session refuses them with 403
        # "suspended", which tells the user why. Reactivation ends them, so an old session never comes back.
        if target.is_active:
            db.execute(delete(UserSession).where(UserSession.user_id == target.id))
    db.commit()

    stmt, _ = _user_rows_query()
    row = db.execute(stmt.where(User.id == target.id)).first()
    if row is None:  # the user was loaded above, so this only happens if it was deleted meanwhile
        raise HTTPException(status_code=404, detail="User not found")
    return AdminUserRow(**_row(*row))


@router.post("/users/{user_id}/sign-out", status_code=204)
def sign_out_everywhere(user_id: PathId, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> None:
    """End every session of one user, so they must sign in again."""
    target = _get_user(db, user_id)
    db.execute(delete(UserSession).where(UserSession.user_id == target.id))
    activity.record(db, events.ADMIN_SIGNED_OUT_USER, target.id, actor_id=admin.id)
    db.commit()


# ---------- activity ----------


@router.post("/notifications", response_model=NotificationSent, status_code=201)
def send_notification(
    body: NotificationSend, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> NotificationSent:
    """Send a message to one user, or to every active user when no user is named."""
    if body.user_id is None:
        ids = notes.active_user_ids(db)
        detail = f"everyone: {body.title}"
    else:
        target = _get_user(db, body.user_id)
        ids = [target.id]
        detail = f"{target.email}: {body.title}"
    sent = notes.notify(db, ids, body.title.strip(), body.body.strip())
    activity.record(db, events.ADMIN_NOTIFIED, body.user_id, actor_id=admin.id, detail=detail)
    db.commit()
    return NotificationSent(sent=sent)


def _as_report(r: IssueReport, who: User | None) -> AdminReport:
    return AdminReport(
        id=r.id,
        user_id=r.user_id,
        email=who.email if who else None,
        display_name=who.display_name if who else None,
        message=r.message,
        page=r.page,
        status=r.status,
        reply=r.reply,
        created_at=_utc(r.created_at),
        resolved_at=_utc(r.resolved_at) if r.resolved_at else None,
    )


@router.get("/reports", response_model=AdminReportList)
def list_reports(
    status: str = Query("open", pattern="^(open|resolved|all)$"), db: Session = Depends(get_db)
) -> AdminReportList:
    """Problem reports from the ad maker, newest first (open ones by default)."""
    q = select(IssueReport, User).join(User, User.id == IssueReport.user_id, isouter=True)
    if status != "all":
        q = q.where(IssueReport.status == status)
    rows = db.execute(q.order_by(IssueReport.id.desc()).limit(100)).all()
    open_count = db.scalar(select(func.count()).select_from(IssueReport).where(IssueReport.status == "open"))
    return AdminReportList(open=open_count or 0, items=[_as_report(r, u) for r, u in rows])


@router.post("/reports/{report_id}/resolve", response_model=AdminReport)
def resolve_report(
    report_id: PathId, body: ReportResolve, admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> AdminReport:
    """Close a report. A reply, if written, reaches the person under their bell."""
    report = db.get(IssueReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    reply = body.reply.strip()
    report.status = "resolved"
    report.reply = reply or None
    report.resolved_at = datetime.now(UTC)
    if report.user_id is not None:
        notes.notify(
            db, [report.user_id], "We looked at your problem report", reply or "Thank you. We have looked into it."
        )
    activity.record(db, events.ADMIN_RESOLVED_REPORT, report.user_id, actor_id=admin.id, detail=f"report {report.id}")
    db.commit()
    return _as_report(report, db.get(User, report.user_id) if report.user_id else None)


@router.get("/notifications/sent", response_model=list[SentNotification])
def sent_notifications(db: Session = Depends(get_db)) -> list[SentNotification]:
    """The messages admins sent recently, one line per message (an everyone-message is one line)."""
    rows = db.execute(
        select(ActivityEvent)
        .where(ActivityEvent.event_type == events.ADMIN_NOTIFIED)
        .order_by(ActivityEvent.id.desc())
        .limit(30)
    ).scalars()
    return [SentNotification(at=_utc(e.created_at), detail=e.detail or "") for e in rows]


@router.get("/activity", response_model=EventPage)
def list_activity(
    period: Literal["all", "today", "7d", "30d", "custom"] = "all",
    start: date | None = None,
    end: date | None = None,
    group: Literal["all", "signin", "content", "account", "admin"] = "all",
    event_type: str | None = Query(default=None, max_length=40),
    user_id: QueryId = None,
    page: int = Query(default=1, ge=1, le=100_000),
    per_page: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> EventPage:
    """Return one page of the activity log, newest first, with optional filters."""
    if event_type and event_type not in events.ALL_EVENTS:
        raise HTTPException(status_code=422, detail="Unknown event type.")
    d_start = d_end = None
    if period != "all":
        d_start, d_end = _range(period, start, end)
    stmt = _filtered_events(d_start, d_end, group, event_type, user_id)
    total = _count(db, select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.scalars(
        stmt.order_by(ActivityEvent.created_at.desc(), ActivityEvent.id.desc())
        .limit(per_page)
        .offset((page - 1) * per_page)
    ).all()
    return EventPage(items=[_event(e) for e in rows], total=total, page=page, per_page=per_page)


# ---------- CSV downloads ----------


def _csv_response(name: str, body: str) -> Response:
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return Response(
        content="﻿" + body,  # BOM so Excel shows Bangla names correctly
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}-{stamp}.csv"'},
    )


@router.get("/export/users.csv", **binary_route("text/csv", description="The user list."))
def export_users(
    q: str | None = Query(default=None, max_length=100),
    status: Literal["all", "active", "suspended"] = "all",
    role: Literal["all", "user", "admin"] = "all",
    language: Literal["all", "en", "bn"] = "all",
    db: Session = Depends(get_db),
) -> Response:
    """Download the filtered user list as CSV, with spreadsheet formulas neutralised."""
    stmt, _ = _filtered_users(q, status, role, language)
    rows = db.execute(stmt.order_by(User.id).limit(EXPORT_LIMIT)).all()
    body = to_csv(
        [
            "id", "name", "email", "business", "language", "role", "status", "demo",
            "joined", "last_active", "sign_ins", "brands", "products", "ads", "suspended_at",
        ],
        (
            (
                r.id, r.display_name, r.email, r.business_name, r.language, r.role,
                "active" if r.is_active else "suspended", "yes" if r.is_demo else "no",
                r.created_at.isoformat(),
                r.last_active.isoformat() if r.last_active else "",
                r.sign_ins, r.brands, r.products, r.ads,
                r.suspended_at.isoformat() if r.suspended_at else "",
            )
            for r in (AdminUserRow(**_row(*row)) for row in rows)
        ),
    )  # fmt: skip
    return _csv_response("adbanao-users", body)


@router.get("/export/activity.csv", **binary_route("text/csv", description="The activity log."))
def export_activity(
    period: Literal["all", "today", "7d", "30d", "custom"] = "30d",
    start: date | None = None,
    end: date | None = None,
    group: Literal["all", "signin", "content", "account", "admin"] = "all",
    event_type: str | None = Query(default=None, max_length=40),
    user_id: QueryId = None,
    db: Session = Depends(get_db),
) -> Response:
    """Download the filtered activity log as CSV, with spreadsheet formulas neutralised."""
    d_start = d_end = None
    if period != "all":
        d_start, d_end = _range(period, start, end)
    stmt = _filtered_events(d_start, d_end, group, event_type, user_id)
    rows = db.scalars(stmt.order_by(ActivityEvent.created_at.desc(), ActivityEvent.id.desc()).limit(EXPORT_LIMIT)).all()
    body = to_csv(
        ["id", "time_utc", "event", "detail", "user_id", "user_email", "by_admin_email"],
        (
            (
                e.id,
                e.created_at.isoformat(),
                e.event_type,
                e.detail,
                e.user_id,
                e.user.email if e.user else "",
                e.actor.email if e.actor else "",
            )
            for e in rows
        ),
    )
    return _csv_response("adbanao-activity", body)
