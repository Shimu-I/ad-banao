"""Admin console routes: numbers, users, activity log, controls and CSV downloads.

HTTP only: each route calls one method of AdminService (app/services/admin.py) or AdminStatsService
(app/services/admin_stats.py). Every route needs an active admin who signed in on the admin page (`require_admin`).
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.v1.common import PathId, binary_route, picture_response
from app.api.v1.deps import Admin, AdminStats, VerifiedAdmin, require_admin
from app.db.models import User
from app.schemas.admin import (
    AdminUserContent,
    AdminUserDetail,
    AdminUserRow,
    AdminUserUpdate,
    Analytics,
    EventPage,
    Overview,
    UserPage,
)
from app.schemas.admin_queries import (
    ActivityExportQuery,
    ActivityPageQuery,
    AnalyticsQuery,
    PeriodQuery,
    UserPageQuery,
    UserQuery,
)
from app.schemas.notifications import NotificationListQuery, NotificationSend, NotificationSent, SentNotificationPage
from app.schemas.reports import AdminReport, AdminReportList, ReportListQuery, ReportResolve

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/session", operation_id="check_admin_session", status_code=204)
def check_session() -> None:
    """Answer 204 when this browser signed in on the admin page; `require_admin` refuses everybody else."""


@router.get("/overview", operation_id="get_admin_overview", response_model=Overview)
def overview(query: Annotated[PeriodQuery, Query()], stats: AdminStats) -> Overview:
    """Return the admin dashboard numbers: users, sign-ups, activity and content counts."""
    return stats.overview(query)


@router.get("/analytics", operation_id="get_admin_analytics", response_model=Analytics)
def analytics(query: Annotated[AnalyticsQuery, Query()], stats: AdminStats) -> Analytics:
    """Platform health for one period: accounts, ad creation, engagement levels and when people use the app."""
    return stats.analytics(query)


@router.get("/users", operation_id="list_users", response_model=UserPage)
def list_users(query: Annotated[UserPageQuery, Query()], admin: Admin) -> UserPage:
    """Return one page of users, filtered by search text, role and status."""
    return admin.list_users(query)


@router.get("/users/{user_id}", operation_id="get_user", response_model=AdminUserDetail)
def user_detail(user_id: PathId, admin: Admin) -> AdminUserDetail:
    """Return one user's details, counts and recent activity."""
    return admin.user_detail(user_id)


@router.get("/users/{user_id}/content", operation_id="get_user_content", response_model=AdminUserContent)
def user_content(user_id: PathId, admin: Admin) -> AdminUserContent:
    """What this user has made: brands, products and ads, newest first, up to 100 of each."""
    return admin.user_content(user_id)


@router.get(
    "/ads/{ad_id}/image",
    operation_id="get_user_ad_image",
    **binary_route("image/png", description="One user's ad picture, for an admin.", linked=True),
)
def admin_ad_image(ad_id: PathId, admin: Admin) -> Response:
    """The rendered picture of any user's ad. Reading it is not a download and is not logged as one."""
    return picture_response(admin.ad_picture(ad_id), "private, no-store")


@router.patch("/users/{user_id}", operation_id="update_user", response_model=AdminUserRow)
def update_user(user_id: PathId, body: AdminUserUpdate, admin: Admin, me: User = VerifiedAdmin) -> AdminUserRow:
    """Change one user's status or role, with the safeguards for self and the last admin."""
    return admin.update_user(me.id, user_id, body)


@router.post("/users/{user_id}/sign-out", operation_id="sign_out_user", status_code=204)
def sign_out_everywhere(user_id: PathId, admin: Admin, me: User = VerifiedAdmin) -> None:
    """End every session of one user, so they must sign in again."""
    admin.sign_out_everywhere(me.id, user_id)


@router.post("/notifications", operation_id="send_notification", response_model=NotificationSent, status_code=201)
def send_notification(body: NotificationSend, admin: Admin, me: User = VerifiedAdmin) -> NotificationSent:
    """Send a message to one user, or to every active user when no user is named."""
    return admin.send_message(me.id, body)


@router.get("/reports", operation_id="list_reports", response_model=AdminReportList)
def list_reports(query: Annotated[ReportListQuery, Query()], admin: Admin) -> AdminReportList:
    """One page of problem reports from the ad maker, newest first (open ones by default)."""
    return admin.list_reports(query)


@router.post("/reports/{report_id}/resolve", operation_id="resolve_report", response_model=AdminReport)
def resolve_report(report_id: PathId, body: ReportResolve, admin: Admin, me: User = VerifiedAdmin) -> AdminReport:
    """Close a report. A reply, if written, reaches the person under their bell."""
    return admin.resolve_report(me.id, report_id, body)


@router.get("/notifications/sent", operation_id="list_sent_notifications", response_model=SentNotificationPage)
def sent_notifications(query: Annotated[NotificationListQuery, Query()], admin: Admin) -> SentNotificationPage:
    """One page of the messages admins sent, newest first, one line per message (an everyone-message is one line)."""
    return admin.sent_messages(query)


@router.get("/activity", operation_id="list_activity", response_model=EventPage)
def list_activity(query: Annotated[ActivityPageQuery, Query()], admin: Admin) -> EventPage:
    """Return one page of the activity log, newest first, with optional filters."""
    return admin.list_activity(query)


def _csv_response(name: str, body: str) -> Response:
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return Response(
        content="\ufeff" + body,  # BOM so Excel shows Bangla names correctly
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}-{stamp}.csv"'},
    )


@router.get("/export/users.csv", operation_id="export_users", **binary_route("text/csv", description="The user list."))
def export_users(query: Annotated[UserQuery, Query()], admin: Admin) -> Response:
    """Download the filtered user list as CSV, with spreadsheet formulas neutralised."""
    return _csv_response("adbanao-users", admin.users_csv(query))


@router.get(
    "/export/activity.csv", operation_id="export_activity", **binary_route("text/csv", description="The activity log.")
)
def export_activity(query: Annotated[ActivityExportQuery, Query()], admin: Admin) -> Response:
    """Download the filtered activity log as CSV, with spreadsheet formulas neutralised."""
    return _csv_response("adbanao-activity", admin.activity_csv(query))
