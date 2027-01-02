"""SQLAlchemy queries, one repository per aggregate; no business rules here (P2-03, P2-04)."""

from app.repositories.account_data import AccountDataRepository, OwnedRows
from app.repositories.activity import ActivityRepository
from app.repositories.admin_stats import AdminStatsRepository
from app.repositories.admin_users import AdminUserRepository
from app.repositories.briefs import AudienceRepository, BriefRepository
from app.repositories.catalogue import AdRepository, BrandRepository, ProductRepository
from app.repositories.check_rules import CheckRuleRepository
from app.repositories.design_specs import DesignSpecRepository, OldVariantRepository
from app.repositories.email_codes import OneTimeCodeRepository, PendingSignupRepository
from app.repositories.files import FileRepository
from app.repositories.health import HealthRepository
from app.repositories.library import LibraryRepository
from app.repositories.notifications import NotificationRepository
from app.repositories.provider_calls import ProviderCallRepository
from app.repositories.quotas import QuotaRepository
from app.repositories.rate_limits import RateLimitRepository
from app.repositories.reports import ReportRepository
from app.repositories.unused_files import UnusedFileRepository
from app.repositories.users import SessionRepository, UserRepository
from app.repositories.workspaces import WorkspaceRepository

__all__ = [
    "AccountDataRepository",
    "ActivityRepository",
    "AdRepository",
    "AdminStatsRepository",
    "AdminUserRepository",
    "AudienceRepository",
    "BrandRepository",
    "BriefRepository",
    "CheckRuleRepository",
    "DesignSpecRepository",
    "FileRepository",
    "HealthRepository",
    "LibraryRepository",
    "NotificationRepository",
    "OldVariantRepository",
    "OneTimeCodeRepository",
    "OwnedRows",
    "PendingSignupRepository",
    "ProductRepository",
    "ProviderCallRepository",
    "QuotaRepository",
    "RateLimitRepository",
    "ReportRepository",
    "SessionRepository",
    "UnusedFileRepository",
    "UserRepository",
    "WorkspaceRepository",
]
