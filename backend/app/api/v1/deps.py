"""Shared request dependencies.

Per-app resources (settings, file storage, AI providers) come from `request.app.state`, where the app factory put
them; nothing here reads a module-level singleton.
"""

from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import Cookie, Depends, Header, Request
from sqlalchemy.orm import Session

from app.ai.router import AiRouter
from app.core.config import Settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.db.models import User, UserSession
from app.db.session import get_db
from app.domain.catalog import Role
from app.domain.email_policy import EmailPolicy
from app.domain.generation import Provider
from app.domain.sentences import say
from app.domain.sessions import Browser
from app.domain.workspaces import WorkspaceContext
from app.jobs.worker import JobWorker
from app.resources import AppResources
from app.services.account_data import AccountDataService
from app.services.accounts import needs_email_verification
from app.services.activity_log import activity_log
from app.services.ad_jobs import ad_job_handler
from app.services.admin import AdminService
from app.services.admin_stats import AdminStatsService
from app.services.ads import AdService
from app.services.auth import AuthService
from app.services.briefs import BriefService
from app.services.catalogue import CatalogueService
from app.services.cutouts import CutoutService
from app.services.email_policy import build_email_policy
from app.services.jobs import JobService
from app.services.notifications import NotificationService
from app.services.opinions import OpinionService, with_opinions
from app.services.profile import ProfileService
from app.services.readiness import ReadinessService
from app.services.reports import ReportService
from app.services.uow import request_units
from app.services.variants import VariantService, with_variants
from app.services.workspaces import WorkspaceService
from app.storage import Storage

SESSION_COOKIE = "adbanao_session"


def get_app_settings(request: Request) -> Settings:
    """The settings of the app serving this request."""
    settings: Settings = request.app.state.settings
    return settings


def get_storage(request: Request) -> Storage:
    """Where this app keeps uploaded files."""
    storage: Storage = request.app.state.resources.storage
    return storage


def get_ai_providers(request: Request) -> list[Provider]:
    """The text AI providers this app tries, in order; empty when no key is set."""
    providers: list[Provider] = request.app.state.resources.providers
    return providers


RequestSettings = Annotated[Settings, Depends(get_app_settings)]
FileStorage = Annotated[Storage, Depends(get_storage)]
AiProviders = Annotated[list[Provider], Depends(get_ai_providers)]


@dataclass(frozen=True)
class RouteResources:
    """Settings, storage and AI providers in one argument, for routes that need more than one of them."""

    settings: Settings
    storage: Storage
    providers: list[Provider]
    ai_router: AiRouter
    drawing_turn: BoundedSemaphore


def get_route_resources(
    request: Request, settings: RequestSettings, storage: FileStorage, providers: AiProviders
) -> RouteResources:
    """Gather the per-app resources; built from the single dependencies, so overriding one of them still applies."""
    of_app: AppResources = request.app.state.resources
    return RouteResources(settings, storage, providers, of_app.ai_router, of_app.drawing_turn)


Resources = Annotated[RouteResources, Depends(get_route_resources)]


def client_address(request: Request, settings: RequestSettings) -> str:
    """The caller's network address: the header the host's proxy writes when one is set, else the connection's."""
    header = settings.app.client_ip_header
    if header and (named := request.headers.get(header, "").strip()):
        return named
    return request.client.host if request.client else "unknown"


ClientAddress = Annotated[str, Depends(client_address)]


def get_browser(request: Request, address: ClientAddress) -> Browser:
    """What a new session remembers about the browser that signs in."""
    return Browser(request.headers.get("user-agent"), address)


def get_auth_service(
    settings: RequestSettings, browser: Browser = Depends(get_browser), db: Session = Depends(get_db)
) -> AuthService:
    """The sign-up, sign-in, email and password use cases on this request's session."""
    return AuthService(request_units(db, activity_log(db)), settings, browser)


Auth = Annotated[AuthService, Depends(get_auth_service)]


def get_current_session(
    request: Request, auth: Auth, token: str | None = Cookie(default=None, alias=SESSION_COOKIE)
) -> UserSession:
    """Return the session for the cookie, or raise 401 (missing, unknown, expired) or 403 (suspended)."""
    if not token:
        raise UnauthorizedError(say("auth.not_signed_in"))
    session = auth.current_session(token)
    # The access line names the person by both ids (RequestIdMiddleware).
    request.state.user_id = session.user_id
    request.state.user_public_id = str(session.user.public_id)
    if not session.user.is_active:
        raise ForbiddenError(say("auth.account_suspended"))
    return session


def get_current_user(session: UserSession = Depends(get_current_session)) -> User:
    """Return the signed-in user."""
    return session.user


READ_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
WORKSPACE_HEADER = "X-Workspace"


def get_workspace(
    request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> WorkspaceContext:
    """The workspace this request works in: the one X-Workspace names (its public id), or the person's only one.

    Every request that is not a plain read needs a role that may change things, so a new route is safe by default.
    """
    change = request.method not in READ_METHODS
    return WorkspaceService(request_units(db)).enter(user.id, request.headers.get(WORKSPACE_HEADER), change=change)


Workspace = Annotated[WorkspaceContext, Depends(get_workspace)]


def get_ad_service(resources: Resources, workspace: Workspace, db: Session = Depends(get_db)) -> AdService:
    """The ad use cases on this request's session; their events go to the activity log after each commit."""
    units = request_units(db, activity_log(db), workspace.workspace_id)
    return AdService(units, resources.storage, resources.providers, resources.settings, resources.drawing_turn)


Ads = Annotated[AdService, Depends(get_ad_service)]


def get_job_service(
    request: Request, resources: Resources, workspace: Workspace, db: Session = Depends(get_db)
) -> JobService:
    """Queue work and read its state; without a running worker (SQLite) a job is run before the request answers."""

    def sessions() -> AbstractContextManager[Session]:
        return nullcontext(db)

    storage, settings, turn = resources.storage, resources.settings, resources.drawing_turn
    ads = ad_job_handler(sessions, storage, resources.providers, settings, turn)
    handler = with_variants(
        sessions, lambda units: VariantService(units, storage, resources.ai_router, settings, turn), ads
    )
    handler = with_opinions(sessions, lambda units: OpinionService(units, storage, resources.ai_router), handler)
    inline = JobWorker(sessions, handler)
    return JobService(request_units(db, None, workspace.workspace_id), request.app.state.job_worker, inline)


Jobs = Annotated[JobService, Depends(get_job_service)]


def get_background(jobs: Jobs, prefer: Annotated[str | None, Header()] = None) -> JobService | None:
    """The job service when the client asked for it with `Prefer: respond-async` (RFC 7240), else None."""
    asked = {part.split(";")[0].strip().lower() for part in (prefer or "").split(",")}
    return jobs if "respond-async" in asked else None


Background = Annotated[JobService | None, Depends(get_background)]


def get_catalogue_service(
    resources: Resources, workspace: Workspace, db: Session = Depends(get_db)
) -> CatalogueService:
    """The brand and product use cases on this request's session; events go to the activity log after commit."""
    units = request_units(db, activity_log(db), workspace.workspace_id)
    return CatalogueService(units, resources.storage, resources.providers, resources.settings, resources.ai_router)


Catalogue = Annotated[CatalogueService, Depends(get_catalogue_service)]


def get_cutout_service(resources: Resources, workspace: Workspace, db: Session = Depends(get_db)) -> CutoutService:
    """Photos without their background, on this request's session."""
    units = request_units(db, activity_log(db), workspace.workspace_id)
    return CutoutService(units, resources.storage, resources.drawing_turn)


Cutouts = Annotated[CutoutService, Depends(get_cutout_service)]


def get_brief_service(resources: Resources, workspace: Workspace, db: Session = Depends(get_db)) -> BriefService:
    """The audience and brief use cases on this request's session; events go to the activity log after commit."""
    return BriefService(request_units(db, activity_log(db), workspace.workspace_id), resources.ai_router)


Briefs = Annotated[BriefService, Depends(get_brief_service)]


def get_variant_service(resources: Resources, workspace: Workspace, db: Session = Depends(get_db)) -> VariantService:
    """The suggestions for a brief on this request's session; events go to the activity log after commit."""
    units = request_units(db, activity_log(db), workspace.workspace_id)
    return VariantService(units, resources.storage, resources.ai_router, resources.settings, resources.drawing_turn)


Variants = Annotated[VariantService, Depends(get_variant_service)]


def get_opinion_service(resources: Resources, workspace: Workspace, db: Session = Depends(get_db)) -> OpinionService:
    """An AI's opinion on an ad, on this request's session."""
    return OpinionService(request_units(db, None, workspace.workspace_id), resources.storage, resources.ai_router)


Opinions = Annotated[OpinionService, Depends(get_opinion_service)]


def get_profile_service(
    settings: RequestSettings, storage: FileStorage, db: Session = Depends(get_db)
) -> ProfileService:
    """The signed-in person's own account details on this request's session."""
    return ProfileService(request_units(db, activity_log(db)), storage, settings)


Profile = Annotated[ProfileService, Depends(get_profile_service)]


def get_admin_service(storage: FileStorage, db: Session = Depends(get_db)) -> AdminService:
    """The admin console's use cases on this request's session."""
    return AdminService(request_units(db, activity_log(db)), storage)


Admin = Annotated[AdminService, Depends(get_admin_service)]


def get_admin_stats_service(db: Session = Depends(get_db)) -> AdminStatsService:
    """The admin numbers on this request's session; it only reads, so it publishes nothing."""
    return AdminStatsService(request_units(db))


AdminStats = Annotated[AdminStatsService, Depends(get_admin_stats_service)]


def get_readiness_service(
    settings: RequestSettings, storage: FileStorage, db: Session = Depends(get_db)
) -> ReadinessService:
    """The checks behind /health/ready and /health/db on this request's session."""
    return ReadinessService(request_units(db), storage, shaping_required=settings.app.env == "production")


Readiness = Annotated[ReadinessService, Depends(get_readiness_service)]


def get_account_data_service(storage: FileStorage, db: Session = Depends(get_db)) -> AccountDataService:
    """Account deletion on this request's session. It needs no workspace: anybody may leave."""
    return AccountDataService(request_units(db, activity_log(db)), storage)


AccountData = Annotated[AccountDataService, Depends(get_account_data_service)]


def get_backup_service(storage: FileStorage, workspace: Workspace, db: Session = Depends(get_db)) -> AccountDataService:
    """Backup and restore of the request's workspace on this request's session."""
    return AccountDataService(request_units(db, activity_log(db), workspace.workspace_id), storage)


Backups = Annotated[AccountDataService, Depends(get_backup_service)]


def get_notification_service(db: Session = Depends(get_db)) -> NotificationService:
    """The bell on this request's session; reading a message is not an activity, so it publishes nothing."""
    return NotificationService(request_units(db))


Notifications = Annotated[NotificationService, Depends(get_notification_service)]


def get_report_service(db: Session = Depends(get_db)) -> ReportService:
    """Problem reports from the ad maker on this request's session."""
    return ReportService(request_units(db, activity_log(db)))


Reports = Annotated[ReportService, Depends(get_report_service)]


ADMIN_VERIFY_DETAIL = say("auth.admin_sign_in_required")


def require_admin(session: UserSession = Depends(get_current_session)) -> User:
    """Only active admins who signed in on the admin page (email, password and secret word).

    Signed out: 401. Not an admin: 403 "Admins only." An admin who signed in on the normal
    page: 403 "Admin sign-in required." so the page can send them to the admin sign-in.
    """
    user = session.user
    if user.role != Role.ADMIN:
        raise ForbiddenError(say("auth.admins_only"))
    if not session.admin_verified:
        raise ForbiddenError(ADMIN_VERIFY_DETAIL)
    return user


def get_verified_user(settings: RequestSettings, user: User = Depends(get_current_user)) -> User:
    """The signed-in user, but only once their email is confirmed (when email is set up on the server)."""
    if needs_email_verification(settings, user):
        raise ForbiddenError(say("auth.confirm_email_first"))
    return user


def get_email_policy(settings: RequestSettings) -> EmailPolicy:
    """The sign-up email rules for this deployment (tests override it to use a fake resolver)."""
    return build_email_policy(settings)


SignupPolicy = Annotated[EmailPolicy, Depends(get_email_policy)]


SignedIn = Depends(get_current_user)
"""The signed-in user, as a route parameter default: `user: User = SignedIn`."""

Verified = Depends(get_verified_user)
"""The signed-in user whose email is confirmed."""

VerifiedAdmin = Depends(require_admin)
"""The admin who signed in on the admin page."""
