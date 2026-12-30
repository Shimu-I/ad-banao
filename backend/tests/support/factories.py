"""Model factories (polyfactory) for every table, with values that fit the columns and a fixed seed (UT-INFRA-001).

`XFactory.build()` makes an unsaved object with its parents (a Product comes with its Brand; pass `brand=...` to use
your own);
`XFactory.create_sync()` also saves it, through the session the `model_factories` fixture binds. A saved brand, product
or ad is in a workspace; `BrandFactory.create_sync(owner=...)` says whose and `owner_of(brand)` tells. Override a field
by keyword: `UserFactory.build(role="admin")`. Values come from the factories' own seeded Random and Faker, so the
same seed gives the same rows; the `seeded_random` fixture reseeds before every test.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, ClassVar, TypeVar

from polyfactory.decorators import post_generated
from polyfactory.factories.sqlalchemy_factory import SQLAlchemyFactory
from sqlalchemy.orm import Session

from app.db.models import (
    Ad,
    AuditEvent,
    Brand,
    CheckResult,
    File,
    Product,
    StoredFile,
    User,
    UserSession,
    VerificationFinding,
    VerificationRun,
    Workspace,
)
from app.domain.check_rules import RULES, RULESET_VERSION
from app.repositories import WorkspaceRepository
from app.services.ad_versions import VersionContent, add_version

SEED = 20261217
EARLIEST = datetime(2025, 1, 1, tzinfo=UTC)
LATEST = datetime(2026, 12, 1, tzinfo=UTC)
TEST_PASSWORD_HASH = "scrypt$test$not-a-real-hash"

T = TypeVar("T")


class ModelFactory(SQLAlchemyFactory[T]):
    """Common settings: the database assigns ids, parents are given explicitly, never random foreign keys."""

    __is_base_factory__ = True
    __set_primary_key__ = False
    __set_foreign_keys__ = False
    __set_relationships__ = False
    __session__: ClassVar[Session | None] = None  # set by the model_factories fixture

    @classmethod
    def parents(cls) -> dict[str, type[ModelFactory[Any]]]:
        """Relationship name -> factory that builds the parent when the caller does not pass one."""
        return {}

    @classmethod
    def process_kwargs(cls, **kwargs: Any) -> dict[str, Any]:
        """Add the missing parents, then let polyfactory fill in the columns."""
        for name, factory in cls.parents().items():
            if name not in kwargs:
                kwargs[name] = factory.build()
        return super().process_kwargs(**kwargs)

    @classmethod
    def public_id(cls) -> uuid.UUID:
        """A public id from the seeded Random, so the same seed gives the same rows."""
        return uuid.UUID(int=cls.__random__.getrandbits(128))

    @classmethod
    def moment(cls) -> datetime:
        """A timezone-aware instant in a fixed window, so it does not depend on today's date."""
        return cls.__faker__.date_time_between(EARLIEST, LATEST, tzinfo=UTC)

    @classmethod
    def sha256(cls) -> str:
        """A random 64-character hex digest."""
        return hashlib.sha256(cls.__random__.randbytes(16)).hexdigest()


class UserFactory(ModelFactory[User]):
    """A normal, active user with a confirmed email address."""

    __model__ = User
    platform_role = "user"
    language = "en"
    status = "active"
    canonical_email = None
    phone = None
    suspended_at = None

    @classmethod
    def process_kwargs(cls, **kwargs: Any) -> dict[str, Any]:
        """Give the account a password; it is kept in its own table, which polyfactory does not fill."""
        kwargs.setdefault("password_hash", TEST_PASSWORD_HASH)
        if "role" in kwargs:
            kwargs["platform_role"] = kwargs.pop("role")
        return super().process_kwargs(**kwargs)

    @classmethod
    def email(cls) -> str:
        """Unique, lower-case, on a reserved example domain."""
        return str(cls.__faker__.unique.safe_email()).lower()

    @classmethod
    def display_name(cls) -> str:
        """A person's name."""
        return str(cls.__faker__.name())[:100]

    @classmethod
    def business_name(cls) -> str:
        """A shop name."""
        return str(cls.__faker__.company())[:200]

    @classmethod
    def created_at(cls) -> datetime:
        """When the account was made."""
        return cls.moment()

    @post_generated
    @classmethod
    def updated_at(cls, created_at: datetime) -> datetime:
        """Same as created_at."""
        return created_at

    @post_generated
    @classmethod
    def email_verified_at(cls, created_at: datetime) -> datetime:
        """Confirmed right after sign-up (invariant 11: only confirmed addresses create content)."""
        return created_at + timedelta(minutes=5)


class UserSessionFactory(ModelFactory[UserSession]):
    """A signed-in browser, valid for 30 days."""

    __model__ = UserSession
    admin_verified_at = None
    user_agent = None
    ip_hash = None

    @classmethod
    def parents(cls) -> dict[str, type[ModelFactory[Any]]]:
        """Built when not given: `user`."""
        return {"user": UserFactory}

    @classmethod
    def token_hash(cls) -> str:
        """Hash of the cookie token."""
        return cls.sha256()

    @classmethod
    def created_at(cls) -> datetime:
        """When the session started."""
        return cls.moment()

    @post_generated
    @classmethod
    def last_seen_at(cls, created_at: datetime) -> datetime:
        """Same as created_at."""
        return created_at

    @post_generated
    @classmethod
    def expires_at(cls, created_at: datetime) -> datetime:
        """30 days after it started."""
        return created_at + timedelta(days=30)


class AuditEventFactory(ModelFactory[AuditEvent]):
    """One sign-in line of the audit log."""

    __model__ = AuditEvent
    action = "login"
    facts: ClassVar[dict[str, Any]] = {}
    subject_type = None
    subject_public_id = None
    request_id = None

    @classmethod
    def parents(cls) -> dict[str, type[ModelFactory[Any]]]:
        """Built when not given: `actor`."""
        return {"actor": UserFactory}

    @classmethod
    def occurred_at(cls) -> datetime:
        """When it happened."""
        return cls.moment()


def _with_archived_at(kwargs: dict[str, Any]) -> dict[str, Any]:
    """`is_archived=True` as the tests write it; the column holds when it happened."""
    if kwargs.pop("is_archived", False):
        kwargs["archived_at"] = kwargs["archived_at"] or EARLIEST
    return kwargs


def owner_of(brand: Brand) -> User:
    """The person whose workspace a saved brand is in."""
    session = ModelFactory.__session__
    return session.get_one(User, session.get_one(Workspace, brand.workspace_id).created_by)


class BrandFactory(ModelFactory[Brand]):
    """A brand with one primary colour."""

    __model__ = Brand
    fonts: ClassVar[list[str]] = []
    tone_notes = None
    vision = None
    style_text = None
    type_pair = None
    whatsapp = None
    page_name = None
    delivery_area = None
    archived_at = None

    @classmethod
    def create_sync(cls, **kwargs: Any) -> Brand:
        """Save a brand in the workspace of `owner`, who is a new person when not given."""
        owner = kwargs.pop("owner", None)
        if "workspace_id" not in kwargs:
            owner = owner or UserFactory.create_sync()
            kwargs["workspace_id"] = WorkspaceRepository(cls.__session__).own(owner.id).workspace_id
        return super().create_sync(**kwargs)

    @classmethod
    def process_kwargs(cls, **kwargs: Any) -> dict[str, Any]:
        """Give the brand its colours; they are kept in their own table, which polyfactory does not fill."""
        kwargs.setdefault("primary_colors", cls.primary_colors())
        return _with_archived_at(super().process_kwargs(**kwargs))

    @classmethod
    def name(cls) -> str:
        """A brand name."""
        return str(cls.__faker__.company())[:200]

    @classmethod
    def primary_colors(cls) -> list[str]:
        """One hex colour."""
        return [str(cls.__faker__.hex_color())]

    @classmethod
    def created_at(cls) -> datetime:
        """When it was made."""
        return cls.moment()

    @post_generated
    @classmethod
    def updated_at(cls, created_at: datetime) -> datetime:
        """Same as created_at."""
        return created_at


class FileFactory(ModelFactory[File]):
    """A stored product photo; give it a workspace, or none for a profile photo."""

    __model__ = File
    kind = "product_photo"
    mime_type = "image/jpeg"
    byte_size = 1000
    width = 800
    height = 800
    deleted_at = None

    @post_generated
    @classmethod
    def storage_key(cls, sha256: str) -> str:
        """The key made from the hash."""
        return f"products/{sha256}.jpg"

    @classmethod
    def created_at(cls) -> datetime:
        """When it was stored."""
        return cls.moment()


class ProductFactory(ModelFactory[Product]):
    """A product with a price in taka (2 decimals) and two features."""

    __model__ = Product
    compare_at_price = None
    unit = None
    archived_at = None

    @classmethod
    def parents(cls) -> dict[str, type[ModelFactory[Any]]]:
        """Built when not given: `brand`."""
        return {"brand": BrandFactory}

    @classmethod
    def create_sync(cls, **kwargs: Any) -> Product:
        """Save a product; `image_sha256=...` gives it a photo with that fingerprint, a file of its workspace."""
        sha256 = kwargs.pop("image_sha256", None)
        brand = kwargs.setdefault("brand", None) or BrandFactory.create_sync()
        kwargs |= {"brand": brand, "workspace_id": brand.workspace_id}
        product = super().create_sync(**kwargs)
        if sha256 is not None:
            product.photo = FileFactory.create_sync(workspace_id=product.workspace_id, sha256=sha256)
            cls.__session__.commit()
        return product

    @classmethod
    def process_kwargs(cls, **kwargs: Any) -> dict[str, Any]:
        """Give the product its features and currency, which polyfactory leaves to other tables."""
        kwargs.setdefault("currency", "BDT")
        kwargs.setdefault("key_features", cls.key_features())
        if "original_price" in kwargs:
            kwargs["compare_at_price"] = kwargs.pop("original_price")
        return _with_archived_at(super().process_kwargs(**kwargs))

    @classmethod
    def name(cls) -> str:
        """Two capitalised words."""
        return " ".join(str(word).capitalize() for word in cls.__faker__.words(2))[:300]

    @classmethod
    def description(cls) -> str:
        """One sentence."""
        return str(cls.__faker__.sentence())

    @classmethod
    def price(cls) -> Decimal:
        """Between 50.00 and 5000.00."""
        return Decimal(cls.__random__.randint(5_000, 500_000)) / 100

    @classmethod
    def key_features(cls) -> list[str]:
        """Two short selling points."""
        return [str(cls.__faker__.word()).capitalize() for _ in range(2)]

    @classmethod
    def created_at(cls) -> datetime:
        """When it was made."""
        return cls.moment()

    @post_generated
    @classmethod
    def updated_at(cls, created_at: datetime) -> datetime:
        """Same as created_at."""
        return created_at


class AdFactory(ModelFactory[Ad]):
    """A draft ad with one version, not approved.

    `scene`, `rendered_image_path` and `content_hash` go to the version, which only a saved ad has. Without a scene the
    ad has no words, as one from before scenes were saved.
    """

    __model__ = Ad
    current_version_id = 0

    @classmethod
    def create_sync(cls, **kwargs: Any) -> Ad:
        """Save an ad and its version 1."""
        scene, key = kwargs.pop("scene", None), kwargs.pop("rendered_image_path", None)
        content_hash = kwargs.pop("content_hash", None) or cls.sha256()
        product = kwargs.setdefault("product", None) or ProductFactory.create_sync()
        kwargs |= {"product": product, "workspace_id": product.workspace_id}
        picture = None
        if key is not None:
            picture = FileFactory.create_sync(workspace_id=product.workspace_id, kind="ad_render", storage_key=key)
        ad = cls.build(**kwargs)
        changed_at = ad.updated_at
        cls.__session__.add(ad)
        cls.__session__.flush()
        add_version(ad, owner_of(product.brand).id, VersionContent(scene, content_hash, picture, None))
        ad.updated_at = changed_at
        cls.__session__.commit()
        return ad

    @classmethod
    def parents(cls) -> dict[str, type[ModelFactory[Any]]]:
        """Built when not given: `product`."""
        return {"product": ProductFactory}

    @classmethod
    def created_at(cls) -> datetime:
        """When it was made."""
        return cls.moment()

    @post_generated
    @classmethod
    def updated_at(cls, created_at: datetime) -> datetime:
        """Same as created_at."""
        return created_at


class VerificationRunFactory(ModelFactory[VerificationRun]):
    """A check run on an ad's current version."""

    __model__ = VerificationRun
    ruleset_version = RULESET_VERSION
    outcome = CheckResult.VERIFIED

    @classmethod
    def create_sync(cls, **kwargs: Any) -> VerificationRun:
        """Save a run; without a `version` it is about a new ad."""
        if "version" not in kwargs:
            kwargs["version"] = AdFactory.create_sync().current_version
        return super().create_sync(**kwargs)

    @classmethod
    def started_at(cls) -> datetime:
        """When the checks began."""
        return cls.moment()

    @post_generated
    @classmethod
    def finished_at(cls, started_at: datetime) -> datetime:
        """Same as started_at."""
        return started_at


class VerificationFindingFactory(ModelFactory[VerificationFinding]):
    """One verified finding."""

    __model__ = VerificationFinding
    result = CheckResult.VERIFIED
    severity = None
    suggestion = None
    evidence = None
    message = "Matches the product facts."

    @classmethod
    def create_sync(cls, **kwargs: Any) -> VerificationFinding:
        """Save a finding; without a `run` it is in a new one."""
        if "run" not in kwargs:
            kwargs["run"] = VerificationRunFactory.create_sync()
        return super().create_sync(**kwargs)

    @classmethod
    def process_kwargs(cls, **kwargs: Any) -> dict[str, Any]:
        """Name a rule, which polyfactory leaves out because it is a link."""
        kwargs.setdefault("rule_code", cls.rule_code())
        return super().process_kwargs(**kwargs)

    @classmethod
    def rule_code(cls) -> str:
        """Which rule."""
        return cls.__random__.choice([rule.code for rule in RULES])


class StoredFileFactory(ModelFactory[StoredFile]):
    """A small photo kept in the database; the key is its primary key."""

    __model__ = StoredFile
    __set_primary_key__ = True
    content_type = "image/jpeg"

    @classmethod
    def data(cls) -> bytes:
        """64 random bytes."""
        return cls.__random__.randbytes(64)

    @post_generated
    @classmethod
    def key(cls, data: bytes) -> str:
        """products/<sha256 of the bytes>.jpg, as storage names photos."""
        return f"products/{hashlib.sha256(data).hexdigest()}.jpg"

    @post_generated
    @classmethod
    def size_bytes(cls, data: bytes) -> int:
        """Length of the bytes."""
        return len(data)

    @classmethod
    def created_at(cls) -> datetime:
        """When it was stored."""
        return cls.moment()


ALL: list[type[ModelFactory[Any]]] = [
    UserFactory, UserSessionFactory, AuditEventFactory, BrandFactory, ProductFactory, AdFactory,
    VerificationRunFactory, VerificationFindingFactory, StoredFileFactory,
]  # fmt: skip


def reseed(seed: int = SEED) -> None:
    """Reset every factory's Random and Faker (they share both) to `seed`."""
    ModelFactory.__faker__.unique.clear()
    ModelFactory.seed_random(seed)
    for factory in (*ALL, FileFactory):  # a file is only made for a product that asks for one
        factory.__random__ = ModelFactory.__random__


def bind(session: Session | None) -> None:
    """Make `create_sync()` save through `session` (None unbinds)."""
    ModelFactory.__session__ = session
