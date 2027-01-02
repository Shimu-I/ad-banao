"""AdminService: users, controls, messages, problem reports, the activity log and CSV downloads.

Nothing here returns password hashes or session tokens. Every control an admin uses is recorded as an event that names
the admin (`actor_id`), written to the activity log after the change is committed (ADR 0018).
"""

from collections.abc import Callable
from datetime import UTC, datetime

from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.db.models import Ad, AuditEvent, IssueReport, User
from app.domain import events
from app.domain.admin_stats import whole_days
from app.domain.ads import scene_text
from app.domain.catalog import Language, Role
from app.domain.csv_export import to_csv
from app.domain.events import DomainEvent
from app.domain.pagination import cut_page
from app.domain.roles import AccountChange, is_demo_email, role_change_problem, status_change_problem
from app.domain.sentences import say
from app.repositories import (
    ActivityRepository,
    AdminStatsRepository,
    AdminUserRepository,
    ReportRepository,
    SessionRepository,
    UserRepository,
)
from app.repositories.activity import EventFilter
from app.repositories.admin_users import SORT_COLUMNS, AccountRow, UserFilter
from app.schemas.admin import (
    AdminUserContent,
    AdminUserDetail,
    AdminUserRow,
    AdminUserUpdate,
    ContentAd,
    ContentBrand,
    ContentProduct,
    EventPage,
    EventRead,
    UsageCount,
    UserPage,
)
from app.schemas.admin_queries import ActivityExportQuery, ActivityPageQuery, UserPageQuery, UserQuery
from app.schemas.notifications import (
    NotificationListQuery,
    NotificationSend,
    NotificationSent,
    SentNotification,
    SentNotificationPage,
)
from app.schemas.reports import AdminReport, AdminReportList, ReportListQuery, ReportResolve
from app.services import notifications as notes
from app.services.admin_periods import chosen_days, user_brief
from app.services.uow import UnitOfWork
from app.services.uploads import PICTURE_MISSING, Picture, stored_picture
from app.storage import Storage

EXPORT_LIMIT = 50_000
CONTENT_LIMIT = 100
RECENT_EVENTS = 20

USER_COLUMNS = (
    "id", "name", "email", "business", "language", "role", "status", "demo",
    "joined", "last_active", "sign_ins", "brands", "products", "ads", "suspended_at",
)  # fmt: skip
ACTIVITY_COLUMNS = ("id", "time_utc", "event", "detail", "user_id", "user_email", "by_admin_email")


class AdminService:
    """The admin console's use cases for one request; the router lets only verified admins reach it.

    Args:
        units: Opens a unit of work (one transaction, events published after commit).
        storage: Where the ads' pictures are kept.
    """

    def __init__(self, units: Callable[[], UnitOfWork], storage: Storage) -> None:
        """Keep the request's resources."""
        self._units = units
        self._storage = storage

    # --- users ---------------------------------------------------------------------------------------------------

    def list_users(self, query: UserPageQuery) -> UserPage:
        """One page of users, filtered by search text, role, status and language."""
        if query.sort not in SORT_COLUMNS:
            raise ValidationFailedError(say("admin.unknown_sort"))
        wanted = _user_filter(query)
        with self._units() as uow:
            users = AdminUserRepository(uow.session)
            rows = users.page(
                wanted,
                sort=query.sort,
                descending=query.direction == "desc",
                limit=query.per_page,
                offset=(query.page - 1) * query.per_page,
            )
            return UserPage(
                items=[_user_row(row) for row in rows],
                total=users.count(wanted),
                page=query.page,
                per_page=query.per_page,
            )

    def user_detail(self, user_id: int) -> AdminUserDetail:
        """One user's details, counts, feature use and recent activity."""
        with self._units() as uow:
            row = _find_user(uow, user_id)
            usage = AdminStatsRepository(uow.session).feature_use_by(user_id)
            recent = ActivityRepository(uow.session).newest(EventFilter(user_id=user_id), limit=RECENT_EVENTS)
            return AdminUserDetail(
                **_user_row(row).model_dump(),
                phone=row.user.phone,
                open_sessions=AdminUserRepository(uow.session).open_sessions(user_id, datetime.now(UTC)),
                has_secret_word=bool(row.user.admin_secret_hash),
                suspended_reason=row.user.suspended_reason,
                usage=[
                    UsageCount(event_type=event_type, count=count)
                    for event_type, count in sorted(usage.items(), key=lambda entry: (-entry[1], entry[0]))
                ],
                recent_events=[_event(event) for event in recent],
            )

    def user_content(self, user_id: int) -> AdminUserContent:
        """What this user has made: brands, products and ads, newest first, up to CONTENT_LIMIT of each."""
        with self._units() as uow:
            _get_user(uow, user_id)
            made = AdminUserRepository(uow.session).made_by(user_id, CONTENT_LIMIT)
            return AdminUserContent(
                brands=[
                    ContentBrand(
                        id=brand.id,
                        name=brand.name,
                        is_archived=brand.is_archived,
                        has_logo=bool(brand.logo_path),
                        created_at=brand.created_at,
                    )
                    for brand in made.brands
                ],
                products=[
                    ContentProduct(
                        id=product.id,
                        name=product.name,
                        brand_name=brand_name,
                        is_archived=product.is_archived,
                        has_photo=bool(product.image_path),
                        created_at=product.created_at,
                    )
                    for product, brand_name in made.products
                ],
                ads=[_content_ad(ad, product_name) for ad, product_name in made.ads],
                brand_total=made.brand_total,
                product_total=made.product_total,
                ad_total=made.ad_total,
            )

    def ad_picture(self, ad_id: int) -> Picture:
        """The rendered PNG of any user's ad. Reading it is not a download and is not logged as one."""
        with self._units() as uow:
            ad = uow.repository(Ad).get(ad_id)
            key = ad.rendered_image_path if ad is not None else None
        return stored_picture(self._storage, key, PICTURE_MISSING)

    # --- controls ------------------------------------------------------------------------------------------------

    def update_user(self, admin_id: int, user_id: int, command: AdminUserUpdate) -> AdminUserRow:
        """Change one user's role or status, with the safeguards for oneself and the last admin."""
        with self._units() as uow:
            target = _get_user(uow, user_id)
            if command.role is None and command.is_active is None:
                raise ValidationFailedError(say("admin.nothing_to_change"))
            _check_change(uow, admin_id, target, command)
            if command.role is not None and command.role != target.role:
                _change_role(uow, admin_id, target, command.role)
            if command.is_active is not None and command.is_active != target.is_active:
                _change_status(uow, admin_id, target, active=command.is_active, reason=command.reason)
            uow.commit()
            return _user_row(_find_user(uow, user_id))

    def sign_out_everywhere(self, admin_id: int, user_id: int) -> None:
        """End every session of one user, so they must sign in again."""
        with self._units() as uow:
            target = _get_user(uow, user_id)
            SessionRepository(uow.session).end_for_user(target.id)
            uow.record(DomainEvent(events.ADMIN_SIGNED_OUT_USER, target.id, actor_id=admin_id))
            uow.commit()

    # --- messages and problem reports ----------------------------------------------------------------------------

    def send_message(self, admin_id: int, command: NotificationSend) -> NotificationSent:
        """Send a message to one user, or to every active user when no user is named."""
        with self._units() as uow:
            if command.user_id is None:
                ids, receiver = UserRepository(uow.session).active_ids(), "everyone"
            else:
                target = _get_user(uow, command.user_id)
                ids, receiver = [target.id], target.email
            sent = notes.notify(uow.session, ids, command.title.strip(), command.body.strip())
            detail = f"{receiver}: {command.title}"
            uow.record(DomainEvent(events.ADMIN_NOTIFIED, command.user_id, detail, actor_id=admin_id))
            uow.commit()
        return NotificationSent(sent=sent)

    def sent_messages(self, query: NotificationListQuery) -> SentNotificationPage:
        """The messages admins sent, newest first, one line per message (an everyone-message is one line)."""
        with self._units() as uow:
            found = ActivityRepository(uow.session).sent_messages(before=query.cursor, limit=query.limit + 1)
            lines, next_cursor = cut_page(found, query.limit, lambda line: line.id)
            items = [SentNotification(at=line.occurred_at, detail=line.detail or "") for line in lines]
        return SentNotificationPage(items=items, next_cursor=next_cursor)

    def list_reports(self, query: ReportListQuery) -> AdminReportList:
        """One page of problem reports, newest first: the open ones, the resolved ones or "all"."""
        with self._units() as uow:
            reports = ReportRepository(uow.session)
            status = None if query.status == "all" else query.status
            found = reports.newest(status, before=query.cursor, limit=query.limit + 1)
            rows, next_cursor = cut_page(found, query.limit, lambda row: row[0].id)
            items = [_report(report, who) for report, who in rows]
            return AdminReportList(items=items, next_cursor=next_cursor, open=reports.count_open())

    def resolve_report(self, admin_id: int, report_id: int, command: ReportResolve) -> AdminReport:
        """Close a report. A reply, if written, reaches the person under their bell."""
        with self._units() as uow:
            report = ReportRepository(uow.session).get(report_id)
            if report is None:
                raise NotFoundError(say("missing.report"))
            reply = command.reply.strip()
            report.status = "resolved"
            report.reply = reply or None
            report.resolved_at = datetime.now(UTC)
            writer = UserRepository(uow.session).get(report.user_id) if report.user_id is not None else None
            if writer is not None:
                answer = reply or say("notice.report_thanks")
                notes.notify(uow.session, [writer.id], say("notice.report_looked_at"), answer)
            detail = f"report {report.id}"
            uow.record(DomainEvent(events.ADMIN_RESOLVED_REPORT, report.user_id, detail, actor_id=admin_id))
            uow.commit()
            return _report(report, writer)

    # --- activity ------------------------------------------------------------------------------------------------

    def list_activity(self, query: ActivityPageQuery) -> EventPage:
        """One page of the activity log, newest first."""
        if query.event_type and query.event_type not in events.ALL_EVENTS:
            raise ValidationFailedError(say("admin.unknown_event"))
        wanted = _event_filter(query)
        with self._units() as uow:
            activity = ActivityRepository(uow.session)
            lines = activity.newest(wanted, limit=query.per_page, offset=(query.page - 1) * query.per_page)
            return EventPage(
                items=[_event(line) for line in lines],
                total=activity.count(wanted),
                page=query.page,
                per_page=query.per_page,
            )

    # --- CSV downloads -------------------------------------------------------------------------------------------

    def users_csv(self, query: UserQuery) -> str:
        """The filtered user list as CSV, with spreadsheet formulas neutralised."""
        with self._units() as uow:
            accounts = AdminUserRepository(uow.session).oldest_first(_user_filter(query), EXPORT_LIMIT)
            rows = [_user_row(account) for account in accounts]
        return to_csv(
            USER_COLUMNS,
            (
                (
                    r.id, r.display_name, r.email, r.business_name, r.language, r.role,
                    "active" if r.is_active else "suspended", "yes" if r.is_demo else "no",
                    r.created_at.isoformat(),
                    r.last_active.isoformat() if r.last_active else "",
                    r.sign_ins, r.brands, r.products, r.ads,
                    r.suspended_at.isoformat() if r.suspended_at else "",
                )
                for r in rows
            ),
        )  # fmt: skip

    def activity_csv(self, query: ActivityExportQuery) -> str:
        """The filtered activity log as CSV, with spreadsheet formulas neutralised."""
        with self._units() as uow:
            lines = ActivityRepository(uow.session).newest(_event_filter(query), limit=EXPORT_LIMIT)
            return to_csv(
                ACTIVITY_COLUMNS,
                (
                    (
                        line.id,
                        line.occurred_at.isoformat(),
                        line.action,
                        line.detail,
                        line.user.id if line.user else None,
                        line.user.email if line.user else "",
                        line.admin.email if line.admin else "",
                    )
                    for line in lines
                ),
            )


def _get_user(uow: UnitOfWork, user_id: int) -> User:
    user = UserRepository(uow.session).get(user_id)
    if user is None:
        raise NotFoundError(say("missing.user"))
    return user


def _find_user(uow: UnitOfWork, user_id: int) -> AccountRow:
    row = AdminUserRepository(uow.session).find(user_id)
    if row is None:
        raise NotFoundError(say("missing.user"))
    return row


def _check_change(uow: UnitOfWork, admin_id: int, target: User, command: AdminUserUpdate) -> None:
    """Refuse a change that would lock an admin, or every admin, out."""
    admins = UserRepository(uow.session).count_active_admins()
    change = AccountChange(
        actor_id=admin_id, target_id=target.id, target_role=target.role, target_active=target.is_active
    )
    problem = None
    if command.role is not None:
        problem = role_change_problem(new_role=command.role, active_admins=admins, **change)
    if problem is None and command.is_active is not None:
        problem = status_change_problem(new_active=command.is_active, active_admins=admins, **change)
    if problem:
        raise ConflictError(problem)


def _change_role(uow: UnitOfWork, admin_id: int, target: User, role: str) -> None:
    detail = f"{target.role} -> {role}"
    uow.record(DomainEvent(events.ADMIN_ROLE_CHANGED, target.id, detail, actor_id=admin_id))
    target.role = role
    if role != Role.ADMIN:  # no longer an admin: forget the secret word
        target.admin_secret_hash = None
        SessionRepository(uow.session).drop_admin_access(target.id)


def _change_status(uow: UnitOfWork, admin_id: int, target: User, *, active: bool, reason: str | None) -> None:
    """Suspend or reactivate.

    Suspension takes effect at once without deleting sessions: get_current_session refuses them with 403 "suspended",
    which tells the user why. Reactivation ends them, so an old session never comes back.
    """
    note = None if active else events.clean_detail(reason)
    target.is_active = active
    target.suspended_at = None if active else datetime.now(UTC)
    target.suspended_reason = note
    name = events.ADMIN_REACTIVATED if active else events.ADMIN_SUSPENDED
    uow.record(DomainEvent(name, target.id, note or "", actor_id=admin_id))
    if active:
        SessionRepository(uow.session).end_for_user(target.id)


def _user_filter(query: UserQuery) -> UserFilter:
    return UserFilter(text=query.q, status=query.status, role=query.role, language=query.language)


def _event_filter(query: ActivityExportQuery) -> EventFilter:
    span = None if query.period == "all" else whole_days(*chosen_days(query.period, query.start, query.end))
    return EventFilter(span=span, group=query.group, event_type=query.event_type, user_id=query.user_id)


def _user_row(row: AccountRow) -> AdminUserRow:
    user = row.user
    return AdminUserRow(
        id=user.id,
        display_name=user.display_name,
        email=user.email,
        business_name=user.business_name,
        language=user.language,
        role=user.role,
        is_active=user.is_active,
        is_demo=is_demo_email(user.email),
        created_at=user.created_at,
        last_active=row.last_active,
        sign_ins=row.sign_ins,
        brands=row.brands,
        products=row.products,
        ads=row.ads,
        suspended_at=user.suspended_at,
    )


def _content_ad(ad: Ad, product_name: str) -> ContentAd:
    return ContentAd(
        id=ad.id,
        product_name=product_name,
        headline=scene_text(ad.scene, "headline"),
        language=scene_text(ad.scene, "language") or Language.EN,
        status=ad.status.value,
        approved=ad.approval_is_valid,
        has_picture=bool(ad.rendered_image_path),
        created_at=ad.created_at,
        updated_at=ad.updated_at,
    )


def _event(event: AuditEvent) -> EventRead:
    return EventRead(
        id=event.id,
        created_at=event.occurred_at,
        event_type=event.action,
        detail=event.detail,
        user=user_brief(event.user) if event.user else None,
        actor=user_brief(event.admin) if event.admin else None,
    )


def _report(report: IssueReport, writer: User | None) -> AdminReport:
    return AdminReport(
        id=report.id,
        user_id=report.user_id,
        email=writer.email if writer else None,
        display_name=writer.display_name if writer else None,
        message=report.message,
        page=report.page,
        status=report.status,
        reply=report.reply,
        created_at=report.created_at,
        resolved_at=report.resolved_at,
    )
