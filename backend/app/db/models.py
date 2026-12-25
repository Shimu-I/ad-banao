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
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy import false as sa_false
from sqlalchemy import true as sa_true
from sqlalchemy.orm import Mapped, mapped_column, relationship, synonym

from app.db.conventions import (
    BIG_ID,
    EMAIL_ADDRESS,
    JSON_DOCUMENT,
    NULLABLE_JSON_DOCUMENT,
    ArchiveMixin,
    PrimaryKey,
    PublicIdMixin,
    TimestampMixin,
    keep_unmapped,
    utcnow,
)
from app.db.session import Base
from app.db.workspace_triggers import WorkspaceFromTrigger
from app.domain.catalog import AccountStatus, Currency, FactorKind, Language, Role
from app.domain.jobs import MAX_ATTEMPTS, JobStatus
from app.domain.sessions import USER_AGENT_LENGTH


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


# When the triggers chose the workspace, it is read again on first use: SQLite's RETURNING gives the value before them.
_READ_WORKSPACE_BACK = {"eager_defaults": False}


class User(PublicIdMixin, TimestampMixin, Base):
    """An account: profile, role, status and whether the email is confirmed.

    What proves who somebody is lives in its own tables (UserCredential, AdminFactor); `password_hash` and
    `admin_secret_hash` read and write them.
    """

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("platform_role in ('user', 'admin')", name="platform_role"),
        CheckConstraint("status in ('active', 'suspended')", name="status"),
    )

    id: Mapped[PrimaryKey]
    email: Mapped[str] = mapped_column(EMAIL_ADDRESS, unique=True, index=True)  # stored lower-case
    # One mailbox, one account: Gmail without dots and +tag. Empty for accounts that were not made by signing up, and
    # for the younger ones of several that shared a mailbox before this was checked.
    canonical_email: Mapped[str | None] = mapped_column(EMAIL_ADDRESS, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(100))
    business_name: Mapped[str | None] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(30))
    language: Mapped[str] = mapped_column(String(5), default=Language.EN)
    platform_role: Mapped[str] = mapped_column(String(10), default=Role.USER, server_default=Role.USER.value)
    role: Mapped[str] = synonym("platform_role")
    status: Mapped[str] = mapped_column(
        String(10), default=AccountStatus.ACTIVE, server_default=AccountStatus.ACTIVE.value
    )
    # Set by an admin's suspension, cleared on reactivation. The note is only shown to admins.
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suspended_reason: Mapped[str | None] = mapped_column(String(300))
    # Set when the person typed the code we emailed. Empty = the address was never confirmed.
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    avatar_path: Mapped[str | None] = mapped_column(
        String(300)
    )  # the person's own profile photo, already cropped by them
    # TODO(P3-11): drop these four. Typed codes live in one_time_codes since migration 0029; nothing reads these.
    email_code_hash: Mapped[str | None] = mapped_column(String(64), deferred=True)
    email_code_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), deferred=True)
    email_code_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), deferred=True)
    email_code_tries: Mapped[int] = mapped_column(server_default="0", deferred=True)

    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    credential: Mapped["UserCredential | None"] = relationship(cascade="all, delete-orphan")
    factors: Mapped[list["AdminFactor"]] = relationship(cascade="all, delete-orphan")

    @property
    def has_avatar(self) -> bool:
        """True when the user has a stored profile photo."""
        return self.avatar_path is not None

    @property
    def is_active(self) -> bool:
        """False while the account is suspended. Queries compare `status`."""
        return self.status == AccountStatus.ACTIVE

    @is_active.setter
    def is_active(self, active: bool) -> None:
        self.status = AccountStatus.ACTIVE if active else AccountStatus.SUSPENDED

    @property
    def password_hash(self) -> str | None:
        """The scrypt hash of the password; None for an account that has none."""
        return self.credential.password_hash if self.credential else None

    @password_hash.setter
    def password_hash(self, value: str) -> None:
        if self.credential is None:
            self.credential = UserCredential(password_hash=value)
        else:
            self.credential.password_hash = value
            self.credential.changed_at = utcnow()

    @property
    def admin_secret_hash(self) -> str | None:
        """The scrypt hash of the admin's secret word (second sign-in factor); None for normal users."""
        factor = self._secret_word()
        return factor.secret_hash if factor else None

    @admin_secret_hash.setter
    def admin_secret_hash(self, value: str | None) -> None:
        factor = self._secret_word()
        if value is None:
            if factor is not None:
                self.factors.remove(factor)
        elif factor is None:
            self.factors.append(AdminFactor(kind=FactorKind.WORD, secret_hash=value))
        else:
            factor.secret_hash, factor.created_at = value, utcnow()

    def _secret_word(self) -> "AdminFactor | None":
        return next((factor for factor in self.factors if factor.kind == FactorKind.WORD), None)


class UserCredential(Base):
    """The password of an account. An account without a row cannot sign in with one."""

    __tablename__ = "user_credentials"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())


class AdminFactor(Base):
    """What an admin proves besides the password: for now a secret word, of which only the scrypt hash is stored."""

    __tablename__ = "admin_factors"
    __table_args__ = (CheckConstraint("kind in ('secret_word')", name="kind"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), primary_key=True)
    secret_hash: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())


class UserSession(Base):
    """One signed-in browser. Logging out deletes the row, which ends the session at once."""

    __tablename__ = "user_sessions"

    id: Mapped[PrimaryKey]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Written at most once an hour (app/domain/sessions.py), so it can be up to an hour behind.
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())
    user_agent: Mapped[str | None] = mapped_column(String(USER_AGENT_LENGTH))
    ip_hash: Mapped[str | None] = mapped_column(String(64))  # see app/domain/sessions.py: not searchable by address
    # Set only when this browser signed in on the admin page with the secret word.
    admin_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped["User"] = relationship(back_populates="sessions")

    @property
    def admin_verified(self) -> bool:
        """True when this session may open the admin area."""
        return self.admin_verified_at is not None

    @admin_verified.setter
    def admin_verified(self, verified: bool) -> None:
        self.admin_verified_at = utcnow() if verified else None


class OneTimeCode(Base):
    """One email that confirms an address or resets a password (P3-02).

    It carries a link (`token_hash`) and, to confirm an address, also a code to type (`code_hash`). Only SHA-256 digests
    are stored. Using either one consumes the row. The link works until `expires_at`, the code for a shorter time after
    `sent_at` (app/domain/one_time_codes.py); `attempts` counts wrong codes.
    """

    __tablename__ = "one_time_codes"
    __table_args__ = (
        CheckConstraint("purpose in ('email_verify', 'password_reset')", name="purpose"),
        Index("ix_one_time_codes_user_purpose", "user_id", "purpose"),
    )

    id: Mapped[PrimaryKey]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[str] = mapped_column(String(20))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    code_hash: Mapped[str | None] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# TODO(P3-11): drop these. Migration 0029 copied them; its downgrade copies the current values back.
keep_unmapped(
    User,
    Column("password_hash", String(300)),
    Column("admin_secret_hash", String(300)),
    Column("role", String(10), nullable=False, server_default=Role.USER.value),
    Column("is_active", Boolean, nullable=False, server_default=sa_true()),
)
keep_unmapped(UserSession, Column("admin_verified", Boolean, nullable=False, server_default=sa_false()))
keep_unmapped(
    OneTimeCode,
    Column("used_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)


class PendingSignup(Base):
    """A sign-up waiting for its emailed code (migration 0010). No account exists until the right code is typed.

    One row per sign-up attempt, found by a random token the sign-up page keeps; only SHA-256 digests of the token
    and of the code are stored, and the password is already scrypt-hashed. Several rows may share an email, so a
    stranger who starts a sign-up with someone else's address cannot change the details of that person's own attempt.
    """

    __tablename__ = "pending_signups"
    __table_args__ = (Index("ix_pending_signups_email", "email"),)

    id: Mapped[PrimaryKey]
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

    id: Mapped[PrimaryKey]
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(40), index=True)
    detail: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    user: Mapped["User | None"] = relationship(foreign_keys=[user_id])
    actor: Mapped["User | None"] = relationship(foreign_keys=[actor_id])


class Workspace(PublicIdMixin, TimestampMixin, ArchiveMixin, Base):
    """The tenant: it owns brands, products and ads (ADR 0010). Everybody has their own; others can be members."""

    __tablename__ = "workspaces"

    id: Mapped[PrimaryKey]
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(60), unique=True)  # for web addresses; random until somebody chooses one
    phone: Mapped[str | None] = mapped_column(String(30))
    default_locale: Mapped[str] = mapped_column(String(5), default=Language.EN, server_default=Language.EN.value)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)


class WorkspaceMember(Base):
    """One person's role in one workspace."""

    __tablename__ = "workspace_members"
    __table_args__ = (CheckConstraint("role in ('owner', 'editor', 'viewer')", name="role"),)

    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(10))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())


class Brand(PublicIdMixin, TimestampMixin, Base):
    """A seller's brand: name, colours, fonts, logo and tone notes."""

    __tablename__ = "brands"
    __table_args__ = (UniqueConstraint("workspace_id", "id"),)
    __mapper_args__ = _READ_WORKSPACE_BACK

    id: Mapped[PrimaryKey]
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT"), server_default=WorkspaceFromTrigger()
    )
    # Who made it. It decides nothing any more; the admin console counts by it until P3-11 drops it.
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    primary_colors: Mapped[list[str]] = mapped_column(JSON_DOCUMENT, default=list)  # hex codes
    secondary_colors: Mapped[list[str]] = mapped_column(JSON_DOCUMENT, default=list)
    fonts: Mapped[list[str]] = mapped_column(JSON_DOCUMENT, default=list)
    logo_path: Mapped[str | None] = mapped_column(String(500))
    tone_notes: Mapped[str | None] = mapped_column(Text)
    is_archived: Mapped[bool] = mapped_column(default=False)

    owner: Mapped["User"] = relationship()
    products: Mapped[list["Product"]] = relationship(
        back_populates="brand", primaryjoin="Brand.id == foreign(Product.brand_id)"
    )


class Product(PublicIdMixin, TimestampMixin, Base):
    """One product's facts and its original photo."""

    __tablename__ = "products"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "brand_id"], ["brands.workspace_id", "brands.id"], ondelete="RESTRICT"),
        UniqueConstraint("workspace_id", "id"),
    )
    __mapper_args__ = _READ_WORKSPACE_BACK

    id: Mapped[PrimaryKey]
    workspace_id: Mapped[int] = mapped_column(BIG_ID, server_default=WorkspaceFromTrigger())
    brand_id: Mapped[int] = mapped_column(BIG_ID, index=True)
    name: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    # Price is nullable so an incomplete profile can be saved; generation is blocked later.
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    original_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), default=Currency.BDT)
    unit: Mapped[str | None] = mapped_column(String(50))  # e.g. "500g", "1L"
    specs: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, default=dict)
    allowed_claims: Mapped[list[str]] = mapped_column(JSON_DOCUMENT, default=list)
    key_features: Mapped[list[str]] = mapped_column(JSON_DOCUMENT, default=list)  # selling points typed by the user
    image_path: Mapped[str | None] = mapped_column(String(500))
    image_sha256: Mapped[str | None] = mapped_column(String(64))  # original photo fingerprint
    is_archived: Mapped[bool] = mapped_column(default=False)

    # Joined by id alone: the workspace is never copied from a parent, the composite key checks that it is the same.
    brand: Mapped[Brand] = relationship(back_populates="products", primaryjoin="Brand.id == foreign(Product.brand_id)")
    ads: Mapped[list["Ad"]] = relationship(back_populates="product", primaryjoin="Product.id == foreign(Ad.product_id)")


class Ad(PublicIdMixin, TimestampMixin, Base):
    """One ad: its words, scene, status, content hash and approval."""

    __tablename__ = "ads"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "product_id"], ["products.workspace_id", "products.id"], ondelete="RESTRICT"
        ),
        UniqueConstraint("workspace_id", "id"),
    )
    __mapper_args__ = _READ_WORKSPACE_BACK

    id: Mapped[PrimaryKey]
    workspace_id: Mapped[int] = mapped_column(BIG_ID, server_default=WorkspaceFromTrigger())
    product_id: Mapped[int] = mapped_column(BIG_ID, index=True)
    headline: Mapped[str | None] = mapped_column(String(300))
    caption: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(10), default=Language.EN)
    template_name: Mapped[str | None] = mapped_column(String(100))
    rendered_image_path: Mapped[str | None] = mapped_column(String(500))
    # Everything needed to draw the ad again: words, size, colour set, background, price text, photo key.
    scene: Mapped[dict[str, Any] | None] = mapped_column(JSON_DOCUMENT)
    status: Mapped[AdStatus] = mapped_column(_enum(AdStatus), default=AdStatus.DRAFT)
    # Hash of the ad's text and rendered image; changes whenever the ad is edited.
    content_hash: Mapped[str | None] = mapped_column(String(64))
    approved_content_hash: Mapped[str | None] = mapped_column(String(64))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    product: Mapped[Product] = relationship(back_populates="ads", primaryjoin="Product.id == foreign(Ad.product_id)")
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

    id: Mapped[PrimaryKey]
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

    id: Mapped[PrimaryKey]
    report_id: Mapped[int] = mapped_column(ForeignKey("verification_reports.id", ondelete="CASCADE"), index=True)
    module: Mapped[CheckModule] = mapped_column(_enum(CheckModule))
    result: Mapped[CheckResult] = mapped_column(_enum(CheckResult))
    severity: Mapped[Severity | None] = mapped_column(_enum(Severity))  # empty when verified
    message: Mapped[str] = mapped_column(Text)
    suggestion: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict[str, Any] | None] = mapped_column(JSON_DOCUMENT)  # e.g. expected vs found values

    report: Mapped[VerificationReport] = relationship(back_populates="checks")


class StoredFile(Base):
    """An uploaded photo kept in the database (STORAGE_BACKEND=database). The key is e.g. products/<sha256>.jpg."""

    __tablename__ = "stored_files"

    key: Mapped[str] = mapped_column(String(500), primary_key=True)
    content_type: Mapped[str] = mapped_column(String(100))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    size_bytes: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Notification(Base):
    """A message for one person, shown under the bell. An admin sends it, or the site does (a new sign-up, a report)."""

    __tablename__ = "notifications"

    id: Mapped[PrimaryKey]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text, default="")
    kind: Mapped[str] = mapped_column(String(30), default="message")  # message, signup, report
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class IssueReport(Base):
    """A problem a person reported from the ad maker. Admins see it under Reports and can answer it."""

    __tablename__ = "issue_reports"

    id: Mapped[PrimaryKey]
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
        CheckConstraint("status in ('queued', 'running', 'succeeded', 'failed')", name="status"),
        Index("ix_jobs_status_run_after", "status", "run_after"),
    )

    id: Mapped[PrimaryKey]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT)
    status: Mapped[str] = mapped_column(String(20), default=JobStatus.QUEUED, server_default=JobStatus.QUEUED.value)
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    max_attempts: Mapped[int] = mapped_column(default=MAX_ATTEMPTS, server_default=str(MAX_ATTEMPTS))
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    locked_by: Mapped[str | None] = mapped_column(String(64))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    result: Mapped[dict[str, Any] | None] = mapped_column(NULLABLE_JSON_DOCUMENT)
    error: Mapped[dict[str, Any] | None] = mapped_column(NULLABLE_JSON_DOCUMENT)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
