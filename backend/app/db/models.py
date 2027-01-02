"""Database models.

Design rules taken from the project's corner cases:

* Brands and products are archived, never hard-deleted while ads still use them
  (foreign keys use RESTRICT).
* An approval belongs to one version of an ad. An edit adds a version, which
  has no approval yet; a stored version never changes.
* Every verification check returns one of three results: verified, issue found
  or cannot verify. An empty or partly unverifiable report is never "verified".
"""

import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    event,
    func,
    select,
    type_coerce,
)
from sqlalchemy import false as sa_false
from sqlalchemy import text as sa_text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapped, Mapper, attributes, column_property, mapped_column, relationship, synonym

from app.db.ad_state import AD_STATE
from app.db.catalogue_values import (
    CLAIM_LENGTH,
    HEX_COLOR,
    SPEC_NAME_LENGTH,
    WHATSAPP_LENGTH,
    WHATSAPP_NUMBER,
    kept_claims,
)
from app.db.conventions import (
    BIG_ID,
    EMAIL_ADDRESS,
    JSON_DOCUMENT,
    NULLABLE_JSON_DOCUMENT,
    ArchiveMixin,
    PrimaryKey,
    PublicIdMixin,
    TimestampMixin,
    utcnow,
)
from app.db.session import Base
from app.domain.ads import SCENE_VERSION
from app.domain.backdrops import LOOK_VERSION
from app.domain.catalog import (
    AccountStatus,
    AdSize,
    BackgroundSource,
    BrandTrait,
    ColorRole,
    CopySource,
    Currency,
    FactorKind,
    FileKind,
    GenderFocus,
    Language,
    LocationType,
    PostPlatform,
    ReadingLevel,
    Role,
    SpendingLevel,
    WordRule,
)
from app.domain.events import BY_ADMIN, AdEventKind, SubjectType
from app.domain.jobs import MAX_ATTEMPTS, JobStatus
from app.domain.palette import MAX_SWATCHES
from app.domain.quotas import QuotaKind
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
    OPINION = "opinion"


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


def _one_of(column: str, values: type[enum.Enum]) -> CheckConstraint:
    allowed = ", ".join(f"'{one.value}'" for one in values)
    return CheckConstraint(f"{column} in ({allowed})", name=column)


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
    avatar_file_id: Mapped[int | None] = mapped_column(ForeignKey("files.id", ondelete="RESTRICT"), index=True)

    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    credential: Mapped["UserCredential | None"] = relationship(cascade="all, delete-orphan")
    factors: Mapped[list["AdminFactor"]] = relationship(cascade="all, delete-orphan")
    avatar_file: Mapped["File | None"] = relationship(foreign_keys=[avatar_file_id])

    @property
    def has_avatar(self) -> bool:
        """True when the user has a stored profile photo."""
        return self.avatar_file_id is not None

    @property
    def avatar_path(self) -> str | None:
        """Storage key of the person's own profile photo, already cropped by them."""
        return self.avatar_file.storage_key if self.avatar_file else None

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


class AuditEvent(Base):
    """One line of the audit log: who did what to which thing, where and in which request (migration 0049).

    A line outlives what it is about, so the subject is named by its public id and is no foreign key.
    """

    __tablename__ = "audit_events"
    __table_args__ = (
        _one_of("subject_type", SubjectType),
        CheckConstraint("(subject_type is null) = (subject_public_id is null)", name="subject"),
        # Read backwards for the newest first; a descending index would give the same.
        Index("ix_audit_events_workspace_id_occurred_at", "workspace_id", "occurred_at"),
        Index("ix_audit_events_actor_user_id_occurred_at", "actor_user_id", "occurred_at"),
    )

    id: Mapped[PrimaryKey]
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), index=True
    )
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    workspace_id: Mapped[int | None] = mapped_column(ForeignKey("workspaces.id", ondelete="SET NULL"))
    subject_type: Mapped[SubjectType | None] = mapped_column(_enum(SubjectType))
    subject_public_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    action: Mapped[str] = mapped_column(String(40), index=True)
    facts: Mapped[dict[str, Any]] = mapped_column("metadata", JSON_DOCUMENT, default=dict, server_default="{}")
    request_id: Mapped[str | None] = mapped_column(String(64))

    actor: Mapped["User | None"] = relationship(foreign_keys=[actor_user_id])
    subject_user: Mapped["User | None"] = relationship(
        primaryjoin="and_(AuditEvent.subject_type == 'user', foreign(AuditEvent.subject_public_id) == User.public_id)",
        viewonly=True,
    )

    @property
    def detail(self) -> str | None:
        """The short text for the admin pages."""
        detail: str | None = self.facts.get("detail")
        return detail

    @property
    def user(self) -> "User | None":
        """The account the line concerns: the one it was done to, else the one that acted."""
        if self.subject_type == SubjectType.USER or self.action in BY_ADMIN:
            return self.subject_user
        return self.actor

    @property
    def admin(self) -> "User | None":
        """The admin who did it, when it was done to an account."""
        return self.actor if self.action in BY_ADMIN else None


class AdEvent(Base):
    """What happened to a version of an ad, for product analytics (migration 0049). It goes with the ad.

    Asking for other suggestions happens before there is an ad: that line is about the brief and goes with it (0060).
    """

    __tablename__ = "ad_events"
    __table_args__ = (
        _one_of("event", AdEventKind),
        CheckConstraint("(ad_id IS NULL) = (ad_version_id IS NULL)", name="ad"),
        CheckConstraint("ad_id IS NOT NULL OR brief_id IS NOT NULL", name="subject"),
        Index("ix_ad_events_event_occurred_at", "event", "occurred_at"),
    )

    id: Mapped[PrimaryKey]
    ad_id: Mapped[int | None] = mapped_column(ForeignKey("ads.id", ondelete="CASCADE"), index=True)
    ad_version_id: Mapped[int | None] = mapped_column(ForeignKey("ad_versions.id", ondelete="CASCADE"), index=True)
    brief_id: Mapped[int | None] = mapped_column(ForeignKey("briefs.id", ondelete="CASCADE"), index=True)
    event: Mapped[AdEventKind] = mapped_column(_enum(AdEventKind))
    facts: Mapped[dict[str, Any]] = mapped_column("metadata", JSON_DOCUMENT, default=dict, server_default="{}")
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())


class File(PublicIdMixin, Base):
    """A stored picture: what it is and who it belongs to. The bytes are in the storage under `storage_key`.

    The key is made from the content, so the same photo in two workspaces is stored once and has a row in each.
    """

    __tablename__ = "files"
    __table_args__ = (
        _one_of("kind", FileKind),
        UniqueConstraint("workspace_id", "id"),
        UniqueConstraint("workspace_id", "storage_key"),
        Index(
            "ix_files_created_by_storage_key",
            "created_by",
            "storage_key",
            unique=True,
            postgresql_where=sa_text("workspace_id IS NULL"),
            sqlite_where=sa_text("workspace_id IS NULL"),
        ),
    )

    id: Mapped[PrimaryKey]
    # Empty for what belongs to no workspace: profile photos (created_by says whose) and the app's own backgrounds.
    workspace_id: Mapped[int | None] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20))
    storage_key: Mapped[str] = mapped_column(String(500), index=True)
    mime_type: Mapped[str] = mapped_column(String(100))
    # Known for every file stored since P3-05; empty where the migration could not tell without reading the bytes.
    sha256: Mapped[str | None] = mapped_column(String(64))
    byte_size: Mapped[int | None] = mapped_column(BigInteger)
    width: Mapped[int | None]
    height: Mapped[int | None]
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL", use_alter=True),  # users link back to files (avatar_file_id)
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LibraryBackground(Base):
    """A ready background for the ads of all workspaces: what it suits (migration 0059, ADR 0053).

    It is for one look or for one occasion, both ids of the playbook. `families` are the colours it goes with, `tags`
    single words, `fingerprint` 32 hex digits that say what its shapes look like. It goes with its file.
    """

    __tablename__ = "library_backgrounds"
    __table_args__ = (CheckConstraint("(look IS NULL) <> (occasion IS NULL)", name="theme"),)

    file_id: Mapped[int] = mapped_column(BIG_ID, ForeignKey("files.id", ondelete="CASCADE"), primary_key=True)
    look: Mapped[str | None] = mapped_column(String(40))
    occasion: Mapped[str | None] = mapped_column(String(40))
    dark: Mapped[bool]
    families: Mapped[list[str]] = mapped_column(JSON_DOCUMENT)
    tags: Mapped[list[str]] = mapped_column(JSON_DOCUMENT)
    fingerprint: Mapped[str] = mapped_column(String(32))
    look_version: Mapped[int] = mapped_column(default=LOOK_VERSION, server_default="1")  # what an AI was asked about it


class Workspace(PublicIdMixin, TimestampMixin, ArchiveMixin, Base):
    """The tenant: it owns brands, products and ads (ADR 0010). Everybody has their own; others can be members."""

    __tablename__ = "workspaces"

    id: Mapped[PrimaryKey]
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(60), unique=True)  # for web addresses; random until somebody chooses one
    phone: Mapped[str | None] = mapped_column(String(30))
    default_locale: Mapped[str] = mapped_column(String(5), default=Language.EN, server_default=Language.EN.value)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL", use_alter=True),  # users link to files, which link to workspaces
        index=True,
    )


class WorkspaceMember(Base):
    """One person's role in one workspace."""

    __tablename__ = "workspace_members"
    __table_args__ = (CheckConstraint("role in ('owner', 'editor', 'viewer')", name="role"),)

    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(10))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())


def _touch(row: "Brand | Product") -> None:
    """A change of a list is a change of its brand or product, although it is stored in another table."""
    if attributes.instance_state(row).persistent:
        row.updated_at = utcnow()


class _Archivable(ArchiveMixin):
    """`is_archived` as the app and the API know it; what is stored is when it happened."""

    @property
    def is_archived(self) -> bool:
        """Whether the row is hidden and closed for changes."""
        return self.archived_at is not None

    @is_archived.setter
    def is_archived(self, archived: bool) -> None:
        if archived != self.is_archived:
            self.archived_at = utcnow() if archived else None


class Brand(PublicIdMixin, TimestampMixin, _Archivable, Base):
    """A seller's brand: its name and logo, how it looks and speaks, and how buyers reach it."""

    __tablename__ = "brands"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        ForeignKeyConstraint(["workspace_id", "logo_file_id"], ["files.workspace_id", "files.id"], ondelete="RESTRICT"),
        Index(
            "ix_brands_workspace_id_lower_name",
            "workspace_id",
            sa_text("lower(name)"),
            unique=True,
            postgresql_where=sa_text("archived_at IS NULL"),
            sqlite_where=sa_text("archived_at IS NULL"),
        ),
        CheckConstraint(WHATSAPP_NUMBER, name="whatsapp"),
    )

    id: Mapped[PrimaryKey]
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(200), index=True)
    fonts: Mapped[list[str]] = mapped_column(JSON_DOCUMENT, default=list)  # names as typed; ads use type_pair
    logo_file_id: Mapped[int | None] = mapped_column(BIG_ID, index=True)
    tone_notes: Mapped[str | None] = mapped_column(Text)  # how it speaks
    vision: Mapped[str | None] = mapped_column(String(300))  # what it stands for
    style_text: Mapped[str | None] = mapped_column(String(500))  # how its ads look
    type_pair: Mapped[str | None] = mapped_column(String(40))  # an id of the playbook; empty: the app chooses
    whatsapp: Mapped[str | None] = mapped_column(String(WHATSAPP_LENGTH))  # E.164
    page_name: Mapped[str | None] = mapped_column(String(100))
    delivery_area: Mapped[str | None] = mapped_column(String(200))

    products: Mapped[list["Product"]] = relationship(
        back_populates="brand", primaryjoin="Brand.id == foreign(Product.brand_id)"
    )
    colors: Mapped[list["BrandColor"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="BrandColor.position"
    )
    trait_rows: Mapped[list["BrandTraitRow"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    word_rules: Mapped[list["BrandWordRule"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    logo_file: Mapped["File | None"] = relationship(primaryjoin="File.id == foreign(Brand.logo_file_id)")

    @property
    def logo_path(self) -> str | None:
        """Storage key of the logo."""
        return self.logo_file.storage_key if self.logo_file else None

    @property
    def primary_colors(self) -> list[str]:
        """The main colours as #RRGGBB, in the order given."""
        return self._colors_of(ColorRole.PRIMARY)

    @primary_colors.setter
    def primary_colors(self, values: list[str]) -> None:
        self._set_colors(ColorRole.PRIMARY, values)

    @property
    def secondary_colors(self) -> list[str]:
        """The supporting colours as #RRGGBB, in the order given."""
        return self._colors_of(ColorRole.SECONDARY)

    @secondary_colors.setter
    def secondary_colors(self, values: list[str]) -> None:
        self._set_colors(ColorRole.SECONDARY, values)

    @property
    def palette(self) -> list[str]:
        """The swatches an ad's colours are made from: the first five colours, the main ones before the others."""
        return list(dict.fromkeys(self.primary_colors + self.secondary_colors))[:MAX_SWATCHES]

    @property
    def traits(self) -> list[BrandTrait]:
        """The words for the brand's character, always in the order of `BrandTrait`."""
        chosen = {row.trait for row in self.trait_rows}
        return [trait for trait in BrandTrait if trait in chosen]

    @traits.setter
    def traits(self, values: list[BrandTrait]) -> None:
        if set(values) != set(self.traits):
            self.trait_rows = [BrandTraitRow(trait=BrandTrait(value).value) for value in dict.fromkeys(values)]
            _touch(self)

    @property
    def words_always(self) -> list[str]:
        """Phrases that belong in its ads, by the alphabet."""
        return self._phrases(WordRule.ALWAYS)

    @words_always.setter
    def words_always(self, values: list[str]) -> None:
        self._set_phrases(WordRule.ALWAYS, values)

    @property
    def words_never(self) -> list[str]:
        """Phrases that its ads must not use, by the alphabet."""
        return self._phrases(WordRule.NEVER)

    @words_never.setter
    def words_never(self, values: list[str]) -> None:
        self._set_phrases(WordRule.NEVER, values)

    def _phrases(self, kind: WordRule) -> list[str]:
        return sorted((rule.phrase for rule in self.word_rules if rule.kind == kind), key=lambda p: (p.casefold(), p))

    def _set_phrases(self, kind: WordRule, values: list[str]) -> None:
        if set(values) == set(self._phrases(kind)):
            return
        others = [rule for rule in self.word_rules if rule.kind != kind]
        self.word_rules = others + [BrandWordRule(kind=kind.value, phrase=value) for value in dict.fromkeys(values)]
        _touch(self)

    def _colors_of(self, role: ColorRole) -> list[str]:
        return [color.hex.upper() for color in self.colors if color.role == role]

    def _set_colors(self, role: ColorRole, values: list[str]) -> None:
        if [value.upper() for value in values] == self._colors_of(role):
            return
        others = [color for color in self.colors if color.role != role]
        new = [BrandColor(role=role, position=place, hex=value.lower()) for place, value in enumerate(values)]
        self.colors = others + new
        _touch(self)


class BrandColor(Base):
    """One colour of a brand."""

    __tablename__ = "brand_colors"
    __table_args__ = (_one_of("role", ColorRole), CheckConstraint(HEX_COLOR, name="hex"))

    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), primary_key=True)
    role: Mapped[str] = mapped_column(String(10), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)  # from 0, within its role
    hex: Mapped[str] = mapped_column(String(7))  # lower case


class BrandTraitRow(Base):
    """One word for the brand's character."""

    __tablename__ = "brand_traits"
    __table_args__ = (_one_of("trait", BrandTrait),)

    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), primary_key=True)
    trait: Mapped[str] = mapped_column(String(20), primary_key=True)


class BrandWordRule(Base):
    """A phrase the brand's ads always or never use."""

    __tablename__ = "brand_word_rules"
    __table_args__ = (_one_of("kind", WordRule),)

    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(10), primary_key=True)
    phrase: Mapped[str] = mapped_column(String(100), primary_key=True)


class KnownCurrency(Base):
    """A currency a price may be in. The rows come with the schema (app/db/catalogue_values.py)."""

    __tablename__ = "currencies"

    code: Mapped[str] = mapped_column(String(3), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(5))
    minor_units: Mapped[int] = mapped_column(SmallInteger)  # decimals of an amount


class Product(PublicIdMixin, TimestampMixin, _Archivable, Base):
    """One product's facts and its original photo."""

    __tablename__ = "products"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "brand_id"], ["brands.workspace_id", "brands.id"], ondelete="RESTRICT"),
        UniqueConstraint("workspace_id", "id"),
        CheckConstraint("price >= 0", name="price"),
        CheckConstraint("compare_at_price IS NULL OR compare_at_price > price", name="compare_at_price"),
        Index(
            "ix_products_brand_id_lower_name",
            "brand_id",
            sa_text("lower(name)"),
            unique=True,
            postgresql_where=sa_text("archived_at IS NULL"),
            sqlite_where=sa_text("archived_at IS NULL"),
        ),
    )

    id: Mapped[PrimaryKey]
    workspace_id: Mapped[int] = mapped_column(BIG_ID)
    brand_id: Mapped[int] = mapped_column(BIG_ID, index=True)
    name: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    # Price is nullable so an incomplete profile can be saved; generation is blocked later.
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    compare_at_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))  # shown struck through
    currency: Mapped[str] = mapped_column(
        String(3), ForeignKey("currencies.code", ondelete="RESTRICT"), default=Currency.BDT
    )
    unit: Mapped[str | None] = mapped_column(String(50))  # e.g. "500g", "1L"

    original_price: Mapped[Decimal | None] = synonym("compare_at_price")  # its name in the API

    # Joined by id alone: the workspace is never copied from a parent, the composite key checks that it is the same.
    brand: Mapped[Brand] = relationship(back_populates="products", primaryjoin="Brand.id == foreign(Product.brand_id)")
    ads: Mapped[list["Ad"]] = relationship(back_populates="product", primaryjoin="Product.id == foreign(Ad.product_id)")
    features: Mapped[list["ProductFeature"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="ProductFeature.position"
    )
    claims: Mapped[list["ProductClaim"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="ProductClaim.id"
    )
    spec_rows: Mapped[list["ProductSpec"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="ProductSpec.key"
    )

    images: Mapped[list["ProductImage"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ProductImage.position",
        primaryjoin="Product.id == foreign(ProductImage.product_id)",
    )

    @property
    def photo(self) -> "File | None":
        """The original photo the ads show."""
        return next((image.file for image in self.images if image.is_primary), None)

    @photo.setter
    def photo(self, file: "File") -> None:
        image = next((image for image in self.images if image.is_primary), None)
        if image is None:
            place = max((image.position for image in self.images), default=-1) + 1
            self.images.append(ProductImage(workspace_id=file.workspace_id, position=place, is_primary=True, file=file))
        elif image.file is not file:
            image.file, image.cutout = file, None
        else:
            return
        _touch(self)

    @property
    def cutout(self) -> "File | None":
        """The photo without its background, if the seller removed it."""
        return next((image.cutout for image in self.images if image.is_primary), None)

    @cutout.setter
    def cutout(self, file: "File") -> None:
        image = next(image for image in self.images if image.is_primary)
        if image.cutout is not file:
            image.cutout = file
            _touch(self)

    @property
    def cutout_path(self) -> str | None:
        """Storage key of the photo without its background."""
        return self.cutout.storage_key if self.cutout else None

    @property
    def has_cutout(self) -> bool:
        """Whether there is a photo without its background."""
        return self.cutout is not None

    @property
    def image_path(self) -> str | None:
        """Storage key of the photo."""
        return self.photo.storage_key if self.photo else None

    @property
    def image_sha256(self) -> str | None:
        """Fingerprint of the original photo."""
        return self.photo.sha256 if self.photo else None

    @property
    def key_features(self) -> list[str]:
        """Selling points typed by the user, in the order given."""
        return [feature.text for feature in self.features]

    @key_features.setter
    def key_features(self, values: list[str]) -> None:
        if values != self.key_features:
            self.features = [ProductFeature(position=place, text=value) for place, value in enumerate(values)]
            _touch(self)

    @property
    def allowed_claims(self) -> list[str]:
        """What ads may say about the product, in the order given."""
        return [claim.text for claim in self.claims]

    @allowed_claims.setter
    def allowed_claims(self, values: list[str]) -> None:
        self.allow_claims(values, None)

    def allow_claims(self, values: list[str], user_id: int | None) -> None:
        """Replace the claims; one that stays keeps who allowed it and when, a new one gets this person."""
        if values == self.allowed_claims:
            return
        kept = kept_claims(self.allowed_claims, values)
        new = [ProductClaim(text=value, created_by=user_id) for value in values[len(kept) :]]
        self.claims = [self.claims[place] for place in kept] + new
        _touch(self)

    @property
    def specs(self) -> dict[str, Any]:
        """Facts by name; a value is a text, a number or a boolean."""
        return {row.key: row.value for row in self.spec_rows}

    @specs.setter
    def specs(self, values: dict[str, Any]) -> None:
        if repr(sorted(values.items())) != repr(sorted(self.specs.items())):  # repr: 1, 1.0 and True are equal
            self.spec_rows = [ProductSpec(key=key, value=value) for key, value in values.items()]
            _touch(self)


class ProductImage(Base):
    """A picture of a product. One is the primary: the original photo, which ads show."""

    __tablename__ = "product_images"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "product_id"], ["products.workspace_id", "products.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(["workspace_id", "file_id"], ["files.workspace_id", "files.id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(
            ["workspace_id", "cutout_file_id"], ["files.workspace_id", "files.id"], ondelete="RESTRICT"
        ),
        UniqueConstraint("product_id", "file_id"),
        Index(
            "ix_product_images_product_id_primary",
            "product_id",
            unique=True,
            postgresql_where=sa_text("is_primary"),
            sqlite_where=sa_text("is_primary"),
        ),
    )

    product_id: Mapped[int] = mapped_column(BIG_ID, primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)  # from 0
    workspace_id: Mapped[int] = mapped_column(BIG_ID)
    file_id: Mapped[int] = mapped_column(BIG_ID, index=True)
    is_primary: Mapped[bool] = mapped_column(default=False, server_default=sa_false())

    # This picture without its background (P5-16, migration 0061). It belongs to `file` and goes when that changes.
    cutout_file_id: Mapped[int | None] = mapped_column(BIG_ID, index=True)

    file: Mapped[File] = relationship(primaryjoin="File.id == foreign(ProductImage.file_id)")
    cutout: Mapped[File | None] = relationship(primaryjoin="File.id == foreign(ProductImage.cutout_file_id)")


class ProductFeature(Base):
    """One selling point."""

    __tablename__ = "product_features"

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)  # from 0
    text: Mapped[str] = mapped_column(String(CLAIM_LENGTH))


class ProductClaim(Base):
    """One claim the seller vouches for. They are listed by id, so the order is the order of the ids."""

    __tablename__ = "product_claims"

    id: Mapped[PrimaryKey]
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(String(CLAIM_LENGTH))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())


class ProductSpec(Base):
    """One fact by name, such as "weight": "500 g"."""

    __tablename__ = "product_specs"

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    key: Mapped[str] = mapped_column(String(SPEC_NAME_LENGTH), primary_key=True)
    value: Mapped[str | float | bool] = mapped_column(JSON_DOCUMENT)  # JSON keeps 5, "5" and true apart


class Audience(PublicIdMixin, TimestampMixin, _Archivable, Base):
    """A group of buyers a seller described, for more than one ad (P5-07, ADR 0047)."""

    __tablename__ = "audiences"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        CheckConstraint(
            "age_min BETWEEN 13 AND 100 AND age_max BETWEEN 13 AND 100 AND age_min <= age_max", name="ages"
        ),
        _one_of("gender_focus", GenderFocus),
        _one_of("location_type", LocationType),
        _one_of("language", Language),
        _one_of("reading_level", ReadingLevel),
        _one_of("spending", SpendingLevel),
        Index(
            "ix_audiences_workspace_id_lower_name",
            "workspace_id",
            sa_text("lower(name)"),
            unique=True,
            postgresql_where=sa_text("archived_at IS NULL"),
            sqlite_where=sa_text("archived_at IS NULL"),
        ),
    )

    id: Mapped[PrimaryKey]
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(100))
    age_min: Mapped[int] = mapped_column(SmallInteger)
    age_max: Mapped[int] = mapped_column(SmallInteger)
    gender_focus: Mapped[str] = mapped_column(String(10))
    location_type: Mapped[str | None] = mapped_column(String(20))  # empty: anywhere
    language: Mapped[str] = mapped_column(String(2))
    reading_level: Mapped[str] = mapped_column(String(20))
    spending: Mapped[str | None] = mapped_column(String(10))  # empty: any
    interests: Mapped[list[str]] = mapped_column(JSON_DOCUMENT, default=list)  # only read and written as a whole


class Brief(PublicIdMixin, TimestampMixin, _Archivable, Base):
    """What an ad for a product should do and for whom (P5-07, ADR 0047). The planner (P5-10) reads it.

    Goal, segment and occasion are ids of the playbook, whose lists may grow, so the API checks them and not the table.
    """

    __tablename__ = "briefs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "product_id"], ["products.workspace_id", "products.id"], ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["workspace_id", "audience_id"], ["audiences.workspace_id", "audiences.id"], ondelete="RESTRICT"
        ),
        UniqueConstraint("workspace_id", "id"),
        CheckConstraint("(segment IS NULL) <> (audience_id IS NULL)", name="buyers"),
        _one_of("language", Language),
        _one_of("size", AdSize),
    )

    id: Mapped[PrimaryKey]
    workspace_id: Mapped[int] = mapped_column(BIG_ID)
    product_id: Mapped[int] = mapped_column(BIG_ID, index=True)
    goal: Mapped[str] = mapped_column(String(40))
    segment: Mapped[str | None] = mapped_column(String(40))  # the buyers: this or an own audience
    audience_id: Mapped[int | None] = mapped_column(BIG_ID, index=True)
    occasion: Mapped[str | None] = mapped_column(String(40))
    offer_text: Mapped[str | None] = mapped_column(String(200))  # an offer that is more than a lower price
    offer_ends_on: Mapped[date | None] = mapped_column(Date)
    language: Mapped[str] = mapped_column(String(2))
    size: Mapped[str] = mapped_column(String(10))
    notes: Mapped[str | None] = mapped_column(String(500))

    product: Mapped[Product] = relationship(primaryjoin="Product.id == foreign(Brief.product_id)")

    @property
    def product_name(self) -> str:
        """The name of its product, which is also what a list calls the brief."""
        return self.product.name


class DesignSpecRecord(PublicIdMixin, Base):
    """A design the planner made for a brief (P5-10, ADR 0049). It never changes: a new plan adds one.

    `spec` is an app.ai.planner.spec.DesignSpec.
    """

    __tablename__ = "design_specs"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "brief_id"], ["briefs.workspace_id", "briefs.id"], ondelete="RESTRICT"),
        UniqueConstraint("workspace_id", "id"),
        _one_of("source", CopySource),
    )

    id: Mapped[PrimaryKey]
    workspace_id: Mapped[int] = mapped_column(BIG_ID)
    brief_id: Mapped[int] = mapped_column(BIG_ID, index=True)
    playbook_version: Mapped[int]
    source: Mapped[str] = mapped_column(String(20))  # the AI provider, or "basic" for the rules
    spec: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())

    brief: Mapped[Brief] = relationship(primaryjoin="Brief.id == foreign(DesignSpecRecord.brief_id)")
    variants: Mapped[list["AdVariant"]] = relationship(
        back_populates="design",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="AdVariant.number",
        primaryjoin="DesignSpecRecord.id == foreign(AdVariant.design_spec_id)",
    )


class AdVariant(Base):
    """One of the ads drawn for a design, to be picked or thrown away a day later (P5-15, ADR 0054, migration 0060)."""

    __tablename__ = "ad_variants"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "design_spec_id"], ["design_specs.workspace_id", "design_specs.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["workspace_id", "picture_file_id"], ["files.workspace_id", "files.id"], ondelete="RESTRICT"
        ),
        ForeignKeyConstraint(
            ["workspace_id", "background_file_id"], ["files.workspace_id", "files.id"], ondelete="RESTRICT"
        ),
        UniqueConstraint("design_spec_id", "number"),
        CheckConstraint("number BETWEEN 1 AND 3", name="number"),
        _one_of("background_source", BackgroundSource),
    )

    id: Mapped[PrimaryKey]
    workspace_id: Mapped[int] = mapped_column(BIG_ID)
    design_spec_id: Mapped[int] = mapped_column(BIG_ID)
    number: Mapped[int] = mapped_column(SmallInteger)  # from 1, as in the design
    scene: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT)
    content_hash: Mapped[str] = mapped_column(String(64))
    renderer_version: Mapped[int]
    background_source: Mapped[str] = mapped_column(String(20))  # where it really came from; the design may say another
    picture_file_id: Mapped[int] = mapped_column(BIG_ID, index=True)
    background_file_id: Mapped[int | None] = mapped_column(BIG_ID, index=True)  # empty for a picture of the library
    ad_id: Mapped[int | None] = mapped_column(ForeignKey("ads.id", ondelete="SET NULL"), index=True)  # once picked
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), index=True
    )

    design: Mapped[DesignSpecRecord] = relationship(
        back_populates="variants", primaryjoin="DesignSpecRecord.id == foreign(AdVariant.design_spec_id)"
    )
    picture: Mapped[File] = relationship(primaryjoin="File.id == foreign(AdVariant.picture_file_id)")
    background: Mapped[File | None] = relationship(primaryjoin="File.id == foreign(AdVariant.background_file_id)")


class Ad(PublicIdMixin, TimestampMixin, Base):
    """One ad: which product it is for and its current version, which holds what it shows."""

    __tablename__ = "ads"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "product_id"], ["products.workspace_id", "products.id"], ondelete="RESTRICT"
        ),
        # With the ad's own id, so it cannot be a version of another ad. Asked at the commit: they arrive together.
        ForeignKeyConstraint(
            ["id", "current_version_id"],
            ["ad_versions.ad_id", "ad_versions.id"],
            deferrable=True,
            initially="DEFERRED",
        ),
        UniqueConstraint("workspace_id", "id"),
    )

    # Said explicitly, because a column in a foreign key is otherwise not numbered by the database.
    id: Mapped[int] = mapped_column(BIG_ID, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(BIG_ID)
    product_id: Mapped[int] = mapped_column(BIG_ID, index=True)
    # An ad and its first version need each other: 0 stands until the version has its number. The database checks the
    # link at the commit, so an ad without a version is refused.
    current_version_id: Mapped[int] = mapped_column(BIG_ID, default=0)
    # Read only, from the approval and the latest check run of the current version. Setting it stores nothing.
    status: Mapped[AdStatus] = column_property(
        select(type_coerce(AD_STATE.c.state, _enum(AdStatus))).where(AD_STATE.c.ad_id == id).scalar_subquery()
    )

    product: Mapped[Product] = relationship(back_populates="ads", primaryjoin="Product.id == foreign(Ad.product_id)")
    current_version: Mapped["AdVersion | None"] = relationship(
        primaryjoin="AdVersion.id == foreign(Ad.current_version_id)",
        post_update=True,
        passive_deletes="all",  # else the link is emptied before the ad is deleted, which the column refuses
    )

    @property
    def scene(self) -> dict[str, Any] | None:
        """Everything needed to draw the ad again; None for an ad from before scenes were saved."""
        return self.current_version.scene if self.current_version else None

    @property
    def content_hash(self) -> str | None:
        """Fingerprint of the current words, choices and picture."""
        return self.current_version.content_hash if self.current_version else None

    @property
    def rendered_image_path(self) -> str | None:
        """Storage key of the current picture."""
        render = self.current_version.render if self.current_version else None
        return render.storage_key if render else None

    @property
    def approval_is_valid(self) -> bool:
        """Whether the current version is approved; an approval of an earlier one does not count."""
        return self.approved_at is not None

    @property
    def approved_at(self) -> datetime | None:
        """When the current version was approved."""
        approval = self.current_version.approval if self.current_version else None
        return approval.approved_at if approval else None

    @property
    def approved_content_hash(self) -> str | None:
        """Fingerprint of the approved content, when that is the current version."""
        return self.content_hash if self.approval_is_valid else None


class AdVersion(PublicIdMixin, Base):
    """What an ad was after one change. A stored version never changes: every edit adds the next one (ADR 0011)."""

    __tablename__ = "ad_versions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "ad_id"],
            ["ads.workspace_id", "ads.id"],
            ondelete="CASCADE",
            use_alter=True,  # ads link back (current_version_id)
        ),
        ForeignKeyConstraint(["ad_id", "parent_version_id"], ["ad_versions.ad_id", "ad_versions.id"]),
        ForeignKeyConstraint(
            ["workspace_id", "design_spec_id"],
            ["design_specs.workspace_id", "design_specs.id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("ad_id", "version_no"),
        UniqueConstraint("ad_id", "id"),
        UniqueConstraint("workspace_id", "id"),
        CheckConstraint("version_no > 0", name="version_no"),
        _one_of("copy_source", CopySource),
    )

    id: Mapped[PrimaryKey]
    workspace_id: Mapped[int] = mapped_column(BIG_ID)
    ad_id: Mapped[int] = mapped_column(BIG_ID)
    version_no: Mapped[int]  # from 1
    parent_version_id: Mapped[int | None] = mapped_column(BIG_ID)  # the version this one was made from
    design_spec_id: Mapped[int | None] = mapped_column(BIG_ID, index=True)  # the plan it goes back to
    # Words, size, colour set, background, price text, photo key. Empty for ads from before scenes were saved.
    scene: Mapped[dict[str, Any] | None] = mapped_column(NULLABLE_JSON_DOCUMENT)
    scene_schema_version: Mapped[int] = mapped_column(default=SCENE_VERSION)
    renderer_version: Mapped[int | None]  # empty when the picture was drawn before this was recorded
    content_hash: Mapped[str | None] = mapped_column(String(64))
    copy_source: Mapped[str] = mapped_column(String(20))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())

    ad: Mapped[Ad] = relationship(primaryjoin="Ad.id == foreign(AdVersion.ad_id)")
    renders: Mapped[list["AdRender"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="AdRender.size",
        primaryjoin="AdVersion.id == foreign(AdRender.ad_version_id)",
    )
    posts: Mapped[list["AdPostText"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="AdPostText.platform"
    )
    runs: Mapped[list["VerificationRun"]] = relationship(
        back_populates="version", cascade="all, delete-orphan", passive_deletes=True, order_by="VerificationRun.id"
    )
    approval: Mapped["AdApproval | None"] = relationship(
        back_populates="version", cascade="all, delete-orphan", passive_deletes=True
    )

    @property
    def render(self) -> File | None:
        """The finished picture; today a version is drawn in one size."""
        return self.renders[0].file if self.renders else None


@event.listens_for(AdVersion, "before_update")
def _refuse_change(mapper: Mapper[AdVersion], connection: Connection, version: AdVersion) -> None:
    """Keep invariant 2: an approval would otherwise cover content that nobody approved."""
    if any(attributes.get_history(version, column.key).has_changes() for column in mapper.column_attrs):
        raise RuntimeError("A stored ad version never changes; add a new one.")


class AdRender(Base):
    """The finished picture of a version in one size."""

    __tablename__ = "ad_renders"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "ad_version_id"], ["ad_versions.workspace_id", "ad_versions.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(["workspace_id", "file_id"], ["files.workspace_id", "files.id"], ondelete="RESTRICT"),
        _one_of("size", AdSize),
    )

    ad_version_id: Mapped[int] = mapped_column(BIG_ID, primary_key=True)
    size: Mapped[str] = mapped_column(String(10), primary_key=True)
    workspace_id: Mapped[int] = mapped_column(BIG_ID)
    file_id: Mapped[int] = mapped_column(BIG_ID, index=True)

    file: Mapped[File] = relationship(primaryjoin="File.id == foreign(AdRender.file_id)")


class AdPostText(Base):
    """The text to post with a version on one platform."""

    __tablename__ = "ad_post_texts"
    __table_args__ = (_one_of("platform", PostPlatform),)

    ad_version_id: Mapped[int] = mapped_column(ForeignKey("ad_versions.id", ondelete="CASCADE"), primary_key=True)
    platform: Mapped[str] = mapped_column(String(20), primary_key=True)
    body: Mapped[str] = mapped_column(Text)


class AdApproval(Base):
    """Who approved a version, and when. Taken back by deleting it; the activity log keeps the line."""

    __tablename__ = "ad_approvals"

    id: Mapped[PrimaryKey]
    ad_version_id: Mapped[int] = mapped_column(ForeignKey("ad_versions.id", ondelete="CASCADE"), unique=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())

    version: Mapped[AdVersion] = relationship(back_populates="approval")


class CheckRule(Base):
    """A rule ads are checked against. The rows come with the schema (app/domain/check_rules.py)."""

    __tablename__ = "check_rules"
    __table_args__ = (_one_of("module", CheckModule), _one_of("default_severity", Severity))

    code: Mapped[str] = mapped_column(String(50), primary_key=True)
    module: Mapped[CheckModule] = mapped_column(_enum(CheckModule))
    tier: Mapped[int] = mapped_column(SmallInteger)
    default_severity: Mapped[Severity] = mapped_column(_enum(Severity))
    blocking: Mapped[bool]
    description: Mapped[str] = mapped_column(Text)


class VerificationRun(Base):
    """One run of all rules on one version of an ad."""

    __tablename__ = "verification_runs"
    __table_args__ = (
        _one_of("outcome", CheckResult),
        Index("ix_verification_runs_ad_version_id_id", "ad_version_id", "id"),  # the latest run of a version
    )

    id: Mapped[PrimaryKey]
    ad_version_id: Mapped[int] = mapped_column(ForeignKey("ad_versions.id", ondelete="CASCADE"))
    ruleset_version: Mapped[int]
    outcome: Mapped[CheckResult] = mapped_column(_enum(CheckResult))  # the worst finding; never verified without any
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())

    version: Mapped[AdVersion] = relationship(back_populates="runs")
    findings: Mapped[list["VerificationFinding"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True, order_by="VerificationFinding.id"
    )


class VerificationFinding(Base):
    """What one rule found in a run, with its severity, reason, suggestion and evidence."""

    __tablename__ = "verification_findings"
    __table_args__ = (_one_of("result", CheckResult), _one_of("severity", Severity))

    id: Mapped[PrimaryKey]
    run_id: Mapped[int] = mapped_column(ForeignKey("verification_runs.id", ondelete="CASCADE"), index=True)
    rule_code: Mapped[str] = mapped_column(ForeignKey("check_rules.code", ondelete="RESTRICT"), index=True)
    result: Mapped[CheckResult] = mapped_column(_enum(CheckResult))
    severity: Mapped[Severity | None] = mapped_column(_enum(Severity))  # empty when verified
    message: Mapped[str] = mapped_column(Text)
    suggestion: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict[str, Any] | None] = mapped_column(NULLABLE_JSON_DOCUMENT)  # e.g. expected vs found values
    message_code: Mapped[str | None] = mapped_column(String(50))  # names the message, for other languages
    message_values: Mapped[dict[str, Any] | None] = mapped_column(NULLABLE_JSON_DOCUMENT)  # what it mentions
    fixed_by: Mapped[str | None] = mapped_column(String(20))  # who repaired it in the next version

    run: Mapped[VerificationRun] = relationship(back_populates="findings")
    rule: Mapped[CheckRule] = relationship()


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
    # The code and values of a sentence of the site (ADR 0063); empty for what a person wrote.
    title_words: Mapped[dict[str, Any] | None] = mapped_column(NULLABLE_JSON_DOCUMENT)
    body_words: Mapped[dict[str, Any] | None] = mapped_column(NULLABLE_JSON_DOCUMENT)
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


class AiUsage(Base):
    """What one person used of a daily allowance on one UTC day (migration 0048); app.services.quotas has the limits."""

    __tablename__ = "ai_usage"
    __table_args__ = (_one_of("kind", QuotaKind), CheckConstraint("units >= 0", name="units"))

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    kind: Mapped[QuotaKind] = mapped_column(_enum(QuotaKind), primary_key=True)
    units: Mapped[int]


class AiProviderUsage(Base):
    """How many calls one AI provider got on one UTC day, for the whole site (migration 0056, ADR 0048)."""

    __tablename__ = "ai_provider_usage"
    __table_args__ = (CheckConstraint("calls >= 0", name="calls"),)

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    provider: Mapped[str] = mapped_column(String(40), primary_key=True)
    calls: Mapped[int]


class Job(Base):
    """Long work waiting for, held by, or finished by the job worker (ADR 0012, migration 0014).

    `user_id` is the person who asked, or empty for the app's own daily work (migration 0041).
    `payload` is what the work needs, `result` what it made, `error` the refusal as the API would have answered it.
    While it runs, `locked_by` names the claim and `heartbeat_at` says that the worker is still alive.
    """

    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("status in ('queued', 'running', 'succeeded', 'failed')", name="status"),
        Index("ix_jobs_status_run_after", "status", "run_after"),
        # Two servers may both find that a daily job is due; only one of them can queue it.
        Index(
            "ix_jobs_kind_waiting",
            "kind",
            unique=True,
            postgresql_where=sa_text("user_id IS NULL AND finished_at IS NULL"),
            sqlite_where=sa_text("user_id IS NULL AND finished_at IS NULL"),
        ),
    )

    id: Mapped[PrimaryKey]
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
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
