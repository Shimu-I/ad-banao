"""Names of the things we record in the audit log, and the domain event a use case collects. Pure data."""

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum


class SubjectType(StrEnum):
    """What kind of thing an audit line can be about."""

    USER = "user"
    BRAND = "brand"
    PRODUCT = "product"
    AD = "ad"
    AUDIENCE = "audience"
    BRIEF = "brief"


@dataclass(frozen=True)
class Subject:
    """The one thing an event is about, named by its public id because the row itself may be gone later."""

    type: SubjectType
    public_id: uuid.UUID


class AdEventKind(StrEnum):
    """What happened to an ad, for product analytics (ad_events)."""

    CREATED = "created"
    EDITED = "edited"
    REWRITTEN = "rewritten"
    BACKGROUND_PAINTED = "background_painted"
    REVERTED = "reverted"
    CHECKED = "checked"
    APPROVED = "approved"
    DOWNLOADED = "downloaded"
    PICKED = "picked"
    """Made from one of three suggestions; it stands in the place of "created"."""
    REGENERATED = "regenerated"
    """Other suggestions were asked for while there were some. No ad exists yet, so it is about the brief."""


@dataclass(frozen=True)
class AdMoment:
    """Something that happened to one version of an ad; it becomes a line of ad_events next to the audit line.

    Before there is an ad it is about the brief alone.
    """

    kind: AdEventKind
    ad_id: int | None = None
    version_id: int | None = None
    facts: Mapping[str, str | int] = field(default_factory=dict)
    brief_id: int | None = None


@dataclass(frozen=True)
class DomainEvent:
    """Something that happened in a use case; the unit of work publishes it only after its transaction commits.

    Attributes:
        name: One of the event names below (for example AD_APPROVED).
        user_id: The account it concerns, when there is one.
        detail: A short text for the activity log.
        actor_id: The admin who did it, when it was done to someone else's account.
        workspace_id: The workspace it happened in, when it is about business data.
        subject: What it is about; without one it is about the account.
        ad: What happened to an ad, when it is about one.
    """

    name: str
    user_id: int | None = None
    detail: str = ""
    actor_id: int | None = None
    workspace_id: int | None = None
    subject: Subject | None = None
    ad: AdMoment | None = None


SIGNUP = "signup"
LOGIN = "login"
LOGIN_FAILED = "login_failed"
LOGIN_BLOCKED = "login_blocked"  # right password, but the account is suspended
RATE_LIMITED = "rate_limited"  # too many tries from one address or on one account; once per window
LOGOUT = "logout"
PASSWORD_CHANGED = "password_changed"
PASSWORD_RESET = "password_reset"  # set a new password from an emailed link
EMAIL_VERIFIED = "email_verified"
PROFILE_UPDATED = "profile_updated"
BRAND_CREATED = "brand_created"
BRAND_UPDATED = "brand_updated"
BRAND_ARCHIVED = "brand_archived"
BRAND_RESTORED = "brand_restored"
PRODUCT_CREATED = "product_created"
PRODUCT_UPDATED = "product_updated"
PRODUCT_ARCHIVED = "product_archived"
PRODUCT_RESTORED = "product_restored"
AUDIENCE_CREATED = "audience_created"
AUDIENCE_UPDATED = "audience_updated"
AUDIENCE_ARCHIVED = "audience_archived"
AUDIENCE_RESTORED = "audience_restored"
BRIEF_CREATED = "brief_created"
BRIEF_UPDATED = "brief_updated"
BRIEF_ARCHIVED = "brief_archived"
BRIEF_RESTORED = "brief_restored"
AD_CREATED = "ad_created"
AD_UPDATED = "ad_updated"
AD_VERIFIED = "ad_verified"
AD_APPROVED = "ad_approved"
AD_DOWNLOADED = "ad_downloaded"
AD_AI_BACKGROUND = "ad_ai_background"  # asked the AI to paint a background
AD_REWRITTEN = "ad_rewritten"  # asked the AI to rewrite one text
VARIANTS_GENERATED = "variants_generated"  # asked for three ads for a brief
BRAND_LOGO_UPLOADED = "brand_logo_uploaded"
PRODUCT_PHOTO_UPLOADED = "product_photo_uploaded"
COPY_GENERATED = "copy_generated"  # asked for ad text for a product
EMAIL_CODE_SENT = "email_code_sent"
PASSWORD_RESET_REQUESTED = "password_reset_requested"
ADMIN_ROLE_CHANGED = "admin_role_changed"
ADMIN_SUSPENDED = "admin_suspended"
ADMIN_REACTIVATED = "admin_reactivated"
ADMIN_SIGNED_OUT_USER = "admin_signed_out_user"
ADMIN_NOTIFIED = "admin_notified"
BACKUP_RESTORED = "backup_restored"  # put a backup ZIP back into their account
BACKUP_DOWNLOADED = "backup_downloaded"  # downloaded a ZIP of their own data
ACCOUNT_DELETED = "account_deleted"  # a person removed their own account (the line has no name or email)
ISSUE_REPORTED = "issue_reported"  # a person reported a problem with the ad maker
ADMIN_RESOLVED_REPORT = "admin_resolved_report"
ADMIN_LOGIN = "admin_login"
ADMIN_LOGIN_FAILED = "admin_login_failed"

ALL_EVENTS = (
    SIGNUP, LOGIN, LOGIN_FAILED, LOGIN_BLOCKED, RATE_LIMITED, LOGOUT, PASSWORD_CHANGED, PASSWORD_RESET,
    EMAIL_VERIFIED, PROFILE_UPDATED,
    BRAND_CREATED, BRAND_UPDATED, BRAND_ARCHIVED, BRAND_RESTORED,
    PRODUCT_CREATED, PRODUCT_UPDATED, PRODUCT_ARCHIVED, PRODUCT_RESTORED,
    AUDIENCE_CREATED, AUDIENCE_UPDATED, AUDIENCE_ARCHIVED, AUDIENCE_RESTORED,
    BRIEF_CREATED, BRIEF_UPDATED, BRIEF_ARCHIVED, BRIEF_RESTORED,
    AD_CREATED, AD_UPDATED, AD_VERIFIED, AD_APPROVED, AD_DOWNLOADED, AD_AI_BACKGROUND, AD_REWRITTEN,
    VARIANTS_GENERATED, BRAND_LOGO_UPLOADED, PRODUCT_PHOTO_UPLOADED, COPY_GENERATED,
    EMAIL_CODE_SENT, PASSWORD_RESET_REQUESTED,
    ADMIN_ROLE_CHANGED, ADMIN_SUSPENDED, ADMIN_REACTIVATED, ADMIN_SIGNED_OUT_USER, ADMIN_NOTIFIED,
    ISSUE_REPORTED, BACKUP_DOWNLOADED, BACKUP_RESTORED, ACCOUNT_DELETED, ADMIN_RESOLVED_REPORT,
    ADMIN_LOGIN, ADMIN_LOGIN_FAILED,
)  # fmt: skip

# Filter groups shown in the admin page.
GROUPS: dict[str, tuple[str, ...]] = {
    "signin": (LOGIN, LOGIN_FAILED, LOGIN_BLOCKED, RATE_LIMITED, LOGOUT, SIGNUP),
    "content": (
        BRAND_CREATED, BRAND_UPDATED, BRAND_ARCHIVED, BRAND_RESTORED,
        PRODUCT_CREATED, PRODUCT_UPDATED, PRODUCT_ARCHIVED, PRODUCT_RESTORED,
        AUDIENCE_CREATED, AUDIENCE_UPDATED, AUDIENCE_ARCHIVED, AUDIENCE_RESTORED,
        BRIEF_CREATED, BRIEF_UPDATED, BRIEF_ARCHIVED, BRIEF_RESTORED,
        AD_CREATED, AD_UPDATED, AD_VERIFIED, AD_APPROVED, AD_DOWNLOADED, AD_AI_BACKGROUND, AD_REWRITTEN,
        VARIANTS_GENERATED, BRAND_LOGO_UPLOADED, PRODUCT_PHOTO_UPLOADED, COPY_GENERATED,
    ),
    "account": (
        PASSWORD_CHANGED, PASSWORD_RESET, PASSWORD_RESET_REQUESTED, EMAIL_VERIFIED, EMAIL_CODE_SENT, PROFILE_UPDATED,
        ISSUE_REPORTED, BACKUP_DOWNLOADED, BACKUP_RESTORED, ACCOUNT_DELETED,
    ),
    "admin": (
        ADMIN_ROLE_CHANGED, ADMIN_SUSPENDED, ADMIN_REACTIVATED, ADMIN_SIGNED_OUT_USER, ADMIN_NOTIFIED,
        ADMIN_RESOLVED_REPORT,
        ADMIN_LOGIN, ADMIN_LOGIN_FAILED,
    ),
}  # fmt: skip

# Done to an account by somebody else: an admin, or nobody when it came from the server settings or the command line.
# In every other event the account it concerns is also the one that acted.
BY_ADMIN = frozenset(GROUPS["admin"]) - {ADMIN_LOGIN, ADMIN_LOGIN_FAILED}

# Events that show a person actually used the product. Failed or blocked sign-ins and things
# an admin did *to* someone do not make that person "active".
_NOT_USER_ACTIVITY = {LOGIN_FAILED, LOGIN_BLOCKED, RATE_LIMITED, *GROUPS["admin"]}
USER_ACTIVITY = tuple(e for e in ALL_EVENTS if e not in _NOT_USER_ACTIVITY)

# Events that count as an "action" in the Top users list (work done, not just signing in).
ACTIONS = (*GROUPS["content"], PASSWORD_CHANGED, PROFILE_UPDATED)

# The product features the admin analytics count, in the order a person meets them.
FEATURES = (
    BRAND_CREATED, PRODUCT_CREATED, PRODUCT_PHOTO_UPLOADED, BRAND_LOGO_UPLOADED, COPY_GENERATED,
    VARIANTS_GENERATED, AD_CREATED, AD_REWRITTEN, AD_AI_BACKGROUND, AD_VERIFIED, AD_APPROVED, AD_DOWNLOADED,
)  # fmt: skip


def clean_detail(text: str | None, limit: int = 300) -> str | None:
    """Single line, no control characters, shortened. Never raises."""
    if not text:
        return None
    one_line = " ".join("".join(ch if ch.isprintable() else " " for ch in text).split())
    if not one_line:
        return None
    return one_line if len(one_line) <= limit else one_line[: limit - 1] + "…"
