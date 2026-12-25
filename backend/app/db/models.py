"""Database models.

Design rules taken from the project's corner cases:

* Brands and products are archived, never hard-deleted while ads still use them
  (foreign keys use RESTRICT).
* An approval is tied to the exact ad content that was approved. If the ad is
  edited afterwards, the approval stops being valid.
* Every verification check returns one of three results: verified, issue found
  or cannot verify. An empty or partly unverifiable report is never "verified".
"""

import enum
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
)
from sqlalchemy import false as sa_false
from sqlalchemy import true as sa_true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.domain.catalog import Currency, Language, Role
from app.domain.jobs import MAX_ATTEMPTS, JobStatus


def utcnow() -> datetime:
    """Return the current time in UTC."""
    return datetime.now(UTC)


class AdStatus(str, enum.Enum):
    """Where an ad is in its life: draft, needs fix, verified or approved."""

    DRAFT = "draft"
    NEEDS_FIX = "needs_fix"
    VERIFIED = "verified"
    APPROVED = "approved"


class CheckModule(str, enum.Enum):
    """Which check produced a result."""

    PRICE = "price"
    OCR = "ocr"
    CLAIMS = "claims"
    BRAND = "brand"
    INTEGRITY = "integrity"
    QUALITY = "quality"


class CheckResult(str, enum.Enum):
    """The three possible results of a check."""

    VERIFIED = "verified"
    ISSUE_FOUND = "issue_found"
    CANNOT_VERIFY = "cannot_verify"


class Severity(str, enum.Enum):
    """How serious an issue is."""

    CRITICAL = "critical"
    WARNING = "warning"
    SUGGESTION = "suggestion"


def _enum(enum_cls: type[enum.Enum]) -> Enum:
    """Store enum values (e.g. "needs_fix") as plain strings, portable across databases."""
    return Enum(
        enum_cls,
        native_enum=False,
        length=20,
        values_callable=lambda members: [m.value for m in members],
    )


class User(Base):
    """An account: sign-in details, profile, role and email verification state."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)  # stored lower-case
    password_hash: Mapped[str] = mapped_column(String(300))
    display_name: Mapped[str] = mapped_column(String(100))
    business_name: Mapped[str | None] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(30))
    language: Mapped[str] = mapped_column(String(5), default=Language.EN)
    role: Mapped[str] = mapped_column(String(10), default=Role.USER, server_default=Role.USER.value)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=sa_true())
    # Set by an admin's suspension, cleared on reactivation. The note is only shown to admins.
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suspended_reason: Mapped[str | None] = mapped_column(String(300))
    # scrypt hash of the admin's secret word (second sign-in factor). Empty for normal users.
    admin_secret_hash: Mapped[str | None] = mapped_column(String(300))
    # Set when the person typed the code we emailed. Empty = the address was never confirmed.
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    avatar_path: Mapped[str | None] = mapped_column(
        String(300)
    )  # the person's own profile photo, already cropped by them
    email_code_hash: Mapped[str | None] = mapped_column(String(64))
    email_code_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    email_code_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    email_code_tries: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    @property
    def has_avatar(self) -> bool:
        """True when the user has a stored profile photo."""
        return self.avatar_path is not None

    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class UserSession(Base):
    """One signed-in browser. Logging out deletes the row, which ends the session at once."""

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # True only when this browser signed in on the admin page with the secret word.
    admin_verified: Mapped[bool] = mapped_column(default=False, server_default=sa_false())

    user: Mapped["User"] = relationship(back_populates="sessions")


class OneTimeCode(Base):
    """An emailed link for confirming an address or resetting a password (P3-14, migration 0009).

    Only the SHA-256 of the token is stored. A row works once (`used_at`) and until `expires_at`. Typed 6-digit
    confirmation codes still live on users.email_code_* until the identity split (P3-02).
    """

    __tablename__ = "one_time_codes"
    __table_args__ = (
        CheckConstraint("purpose in ('email_verify', 'password_reset')", name="ck_one_time_codes_purpose"),
        Index("ix_one_time_codes_user_purpose", "user_id", "purpose"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[str] = mapped_column(String(20))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PendingSignup(Base):
    """A sign-up waiting for its emailed code (migration 0010). No account exists until the right code is typed.

    One row per sign-up attempt, found by a random token the sign-up page keeps; only SHA-256 digests of the token
    and of the code are stored, and the password is already scrypt-hashed. Several rows may share an email, so a
    stranger who starts a sign-up with someone else's address cannot change the details of that person's own attempt.
    """

    __tablename__ = "pending_signups"
    __table_args__ = (Index("ix_pending_signups_email", "email"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    email: Mapped[str] = mapped_column(String(254))  # stored lower-case, like users.email
    password_hash: Mapped[str] = mapped_column(String(300))
    display_name: Mapped[str] = mapped_column(String(100))
    business_name: Mapped[str | None] = mapped_column(String(200))
    code_hash: Mapped[str] = mapped_column(String(64))
    code_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    code_sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    sends: Mapped[int] = mapped_column(default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ActivityEvent(Base):
    """One line of the activity log.

    `user_id` is who it is about; `actor_id` is set when someone else (an admin) did it. Rows survive if a user is
    ever removed (SET NULL).
    """

    __tablename__ = "activity_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(40), index=True)
    detail: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    user: Mapped["User | None"] = relationship(foreign_keys=[user_id])
    actor: Mapped["User | None"] = relationship(foreign_keys=[actor_id])


class Brand(Base):
    """A seller's brand: name, colours, fonts, logo and tone notes."""

    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(primary_key=True)
    # The owner. Products and ads belong to a user through their brand.
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    primary_colors: Mapped[list[str]] = mapped_column(JSON, default=list)  # hex codes
    secondary_colors: Mapped[list[str]] = mapped_column(JSON, default=list)
    fonts: Mapped[list[str]] = mapped_column(JSON, default=list)
    logo_path: Mapped[str | None] = mapped_column(String(500))
    tone_notes: Mapped[str | None] = mapped_column(Text)
    is_archived: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    owner: Mapped["User"] = relationship()
    products: Mapped[list["Product"]] = relationship(back_populates="brand")


class Product(Base):
    """One product's facts and its original photo."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="RESTRICT"), index=True)
    name: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    # Price is nullable so an incomplete profile can be saved; generation is blocked later.
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    original_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), default=Currency.BDT)
    unit: Mapped[str | None] = mapped_column(String(50))  # e.g. "500g", "1L"
    specs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    allowed_claims: Mapped[list[str]] = mapped_column(JSON, default=list)
    key_features: Mapped[list[str]] = mapped_column(JSON, default=list)  # selling points typed by the user
    image_path: Mapped[str | None] = mapped_column(String(500))
    image_sha256: Mapped[str | None] = mapped_column(String(64))  # original photo fingerprint
    is_archived: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    brand: Mapped[Brand] = relationship(back_populates="products")
    ads: Mapped[list["Ad"]] = relationship(back_populates="product")


class Ad(Base):
    """One ad: its words, scene, status, content hash and approval."""

    __tablename__ = "ads"

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), index=True)
    headline: Mapped[str | None] = mapped_column(String(300))
    caption: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(10), default=Language.EN)
    template_name: Mapped[str | None] = mapped_column(String(100))
    rendered_image_path: Mapped[str | None] = mapped_column(String(500))
    # Everything needed to draw the ad again: words, size, colour set, background, price text, photo key.
    scene: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    status: Mapped[AdStatus] = mapped_column(_enum(AdStatus), default=AdStatus.DRAFT)
    # Hash of the ad's text and rendered image; changes whenever the ad is edited.
    content_hash: Mapped[str | None] = mapped_column(String(64))
    approved_content_hash: Mapped[str | None] = mapped_column(String(64))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    product: Mapped[Product] = relationship(back_populates="ads")
    reports: Mapped[list["VerificationReport"]] = relationship(
        back_populates="ad",
        cascade="all, delete-orphan",
        order_by="VerificationReport.id",
    )

    @property
    def approval_is_valid(self) -> bool:
        """True only if the ad is approved and unchanged since that approval."""
        return (
            self.status == AdStatus.APPROVED
            and self.approved_content_hash is not None
            and self.approved_content_hash == self.content_hash
        )


class VerificationReport(Base):
    """One run of all checks on one content hash of an ad."""

    __tablename__ = "verification_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    ad_id: Mapped[int] = mapped_column(ForeignKey("ads.id", ondelete="CASCADE"), index=True)
    # The ad version this report covers, so stale reports can be recognised.
    content_hash: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    ad: Mapped[Ad] = relationship(back_populates="reports")
    checks: Mapped[list["VerificationCheck"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="VerificationCheck.id",
    )

    @property
    def overall_result(self) -> CheckResult:
        """Worst result wins; no checks at all means nothing was verified."""
        results = {check.result for check in self.checks}
        if CheckResult.ISSUE_FOUND in results:
            return CheckResult.ISSUE_FOUND
        if not results or CheckResult.CANNOT_VERIFY in results:
            return CheckResult.CANNOT_VERIFY
        return CheckResult.VERIFIED


class VerificationCheck(Base):
    """One check result with its severity, reason, suggestion and evidence."""

    __tablename__ = "verification_checks"

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("verification_reports.id", ondelete="CASCADE"), index=True)
    module: Mapped[CheckModule] = mapped_column(_enum(CheckModule))
    result: Mapped[CheckResult] = mapped_column(_enum(CheckResult))
    severity: Mapped[Severity | None] = mapped_column(_enum(Severity))  # empty when verified
    message: Mapped[str] = mapped_column(Text)
    suggestion: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict[str, Any] | None] = mapped_column(JSON)  # e.g. expected vs found values

    report: Mapped[VerificationReport] = relationship(back_populates="checks")


class StoredFile(Base):
    """An uploaded photo kept in the database (STORAGE_BACKEND=database). The key is e.g. products/<sha256>.jpg."""

    __tablename__ = "stored_files"

    key: Mapped[str] = mapped_column(String(500), primary_key=True)
    content_type: Mapped[str] = mapped_column(String(100))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    size_bytes: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))


class Notification(Base):
    """A message for one person, shown under the bell. An admin sends it, or the site does (a new sign-up, a report)."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text, default="")
    kind: Mapped[str] = mapped_column(String(30), default="message")  # message, signup, report
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class IssueReport(Base):
    """A problem a person reported from the ad maker. Admins see it under Reports and can answer it."""

    __tablename__ = "issue_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    message: Mapped[str] = mapped_column(Text)
    page: Mapped[str] = mapped_column(String(40), default="create")
    status: Mapped[str] = mapped_column(String(10), default="open", index=True)  # open or resolved
    reply: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RateLimitBucket(Base):
    """How often one address or account used a group of routes in one fixed window (migration 0015).

    `bucket` is the group, the kind and a digest of the address or account, never the address or email itself.
    """

    __tablename__ = "rate_limit_buckets"

    bucket: Mapped[str] = mapped_column(String(120), primary_key=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True, index=True)
    count: Mapped[int]


class Job(Base):
    """Long work waiting for, held by, or finished by the job worker (ADR 0012, migration 0014).

    `payload` is what the work needs, `result` what it made, `error` the refusal as the API would have answered it.
    While it runs, `locked_by` names the claim and `heartbeat_at` says that the worker is still alive.
    """

    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("status in ('queued', 'running', 'succeeded', 'failed')", name="ck_jobs_status"),
        Index("ix_jobs_status_run_after", "status", "run_after"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default=JobStatus.QUEUED, server_default=JobStatus.QUEUED.value)
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    max_attempts: Mapped[int] = mapped_column(default=MAX_ATTEMPTS, server_default=str(MAX_ATTEMPTS))
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    locked_by: Mapped[str | None] = mapped_column(String(64))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    error: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
