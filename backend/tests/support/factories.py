"""Model factories (polyfactory) for every table, with values that fit the columns and a fixed seed (UT-INFRA-001).

`XFactory.build()` makes an unsaved object with its parents (a Product comes with its Brand and the Brand's owner;
pass `brand=...` to use your own);
`XFactory.create_sync()` also saves it, through the session the `model_factories` fixture binds. Override any field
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
    ActivityEvent,
    Ad,
    AdStatus,
    Brand,
    CheckModule,
    CheckResult,
    File,
    Product,
    StoredFile,
    User,
    UserSession,
    VerificationCheck,
    VerificationReport,
)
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
    email_code_hash = None
    email_code_expires_at = None
    email_code_sent_at = None
    email_code_tries = 0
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


class ActivityEventFactory(ModelFactory[ActivityEvent]):
    """One sign-in line of the activity log."""

    __model__ = ActivityEvent
    event_type = "sign_in"
    detail = None
    actor = None

    @classmethod
    def parents(cls) -> dict[str, type[ModelFactory[Any]]]:
        """Built when not given: `user`."""
        return {"user": UserFactory}

    @classmethod
    def created_at(cls) -> datetime:
        """When it happened."""
        return cls.moment()


def _with_archived_at(kwargs: dict[str, Any]) -> dict[str, Any]:
    """`is_archived=True` as the tests write it; the column holds when it happened."""
    if kwargs.pop("is_archived", False):
        kwargs["archived_at"] = kwargs["archived_at"] or EARLIEST
    return kwargs


class BrandFactory(ModelFactory[Brand]):
    """A brand with one primary colour."""

    __model__ = Brand
    fonts: ClassVar[list[str]] = []
    tone_notes = None
    archived_at = None

    @classmethod
    def parents(cls) -> dict[str, type[ModelFactory[Any]]]:
        """Built when not given: `owner`."""
        return {"owner": UserFactory}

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
    """A draft ad with a headline and one version, not approved.

    `scene`, `rendered_image_path` and `content_hash` go to the version, which only a saved ad has.
    """

    __model__ = Ad
    caption = None
    description = None
    language = "en"
    template_name = None
    status = AdStatus.DRAFT

    @classmethod
    def create_sync(cls, **kwargs: Any) -> Ad:
        """Save an ad and its version 1."""
        scene, key = kwargs.pop("scene", None), kwargs.pop("rendered_image_path", None)
        content_hash = kwargs.pop("content_hash", None) or cls.sha256()
        ad = super().create_sync(**kwargs)
        changed_at, status = ad.updated_at, ad.status
        picture = None
        if key is not None:
            picture = FileFactory.create_sync(workspace_id=ad.workspace_id, kind="ad_render", storage_key=key)
        add_version(ad, ad.product.brand.user_id, VersionContent(scene, content_hash, picture, None))
        ad.updated_at, ad.status = changed_at, status
        cls.__session__.commit()
        return ad

    @classmethod
    def parents(cls) -> dict[str, type[ModelFactory[Any]]]:
        """Built when not given: `product`."""
        return {"product": ProductFactory}

    @classmethod
    def headline(cls) -> str:
        """A short phrase."""
        return str(cls.__faker__.catch_phrase())[:300]

    @classmethod
    def created_at(cls) -> datetime:
        """When it was made."""
        return cls.moment()

    @post_generated
    @classmethod
    def updated_at(cls, created_at: datetime) -> datetime:
        """Same as created_at."""
        return created_at


class VerificationReportFactory(ModelFactory[VerificationReport]):
    """A check run on the ad's current version."""

    __model__ = VerificationReport

    @classmethod
    def parents(cls) -> dict[str, type[ModelFactory[Any]]]:
        """Built when not given: `ad`."""
        return {"ad": AdFactory}

    @classmethod
    def process_kwargs(cls, **kwargs: Any) -> dict[str, Any]:
        """Point the report at the ad's current version, which only a saved ad has."""
        values = super().process_kwargs(**kwargs)
        return {**values, "ad_version_id": values["ad"].current_version_id}

    @post_generated
    @classmethod
    def content_hash(cls, ad: Ad) -> str | None:
        """The content the report covers: the ad's current one."""
        return ad.content_hash

    @classmethod
    def created_at(cls) -> datetime:
        """When the checks ran."""
        return cls.moment()


class VerificationCheckFactory(ModelFactory[VerificationCheck]):
    """One verified check result."""

    __model__ = VerificationCheck
    result = CheckResult.VERIFIED
    severity = None
    suggestion = None
    evidence = None
    message = "Matches the product facts."

    @classmethod
    def parents(cls) -> dict[str, type[ModelFactory[Any]]]:
        """Built when not given: `report`."""
        return {"report": VerificationReportFactory}

    @classmethod
    def module(cls) -> CheckModule:
        """Which check."""
        return cls.__random__.choice(list(CheckModule))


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
    UserFactory, UserSessionFactory, ActivityEventFactory, BrandFactory, ProductFactory, AdFactory,
    VerificationReportFactory, VerificationCheckFactory, StoredFileFactory,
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
