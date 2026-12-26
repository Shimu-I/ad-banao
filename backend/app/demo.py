"""Demo accounts that stay in the database, with some history, for showing AdBanao.

Switched on with SEED_DEMO=true. It runs when the API starts and is safe to repeat: an account
that already exists is left alone (nothing is added twice, nothing is reset). The passwords are
public on purpose (see docs/archive/35-demo-accounts.md), so never use them anywhere real.
"""

import secrets
from datetime import timedelta
from decimal import Decimal
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import activity
from app.db.conventions import utcnow
from app.db.models import Brand, Product, User, Workspace
from app.domain import events
from app.domain.catalog import Language, Role
from app.domain.events import DomainEvent, Subject, SubjectType
from app.domain.security import hash_password
from app.repositories import WorkspaceRepository

DEMO_PASSWORD = "Demo-pass-123"

DemoProduct = tuple[str, str, str | None, list[str]]  # name, price, unit, features


class DemoUser(NamedTuple):
    """One demo account, its brand and products, and the story its activity history tells."""

    email: str
    name: str
    business: str
    phone: str
    language: str
    brand_name: str
    products: list[DemoProduct]
    story: str  # "active", "newcomer" or "suspended"


_USERS: list[DemoUser] = [
    DemoUser(
        "rina@demo.adbanao.test",
        "Rina Akter",
        "Rina's Pickles",
        "01711000001",
        Language.BN,
        "Rina's Pickles",
        [
            ("Mango Pickle 500g", "350", "500g", ["Homemade", "No preservatives"]),
            ("Olive Pickle 250g", "220", "250g", ["Sweet and sour", "Small batch"]),
        ],
        "active",
    ),
    DemoUser(
        "karim@demo.adbanao.test",
        "Karim Hossain",
        "Karim Fashion House",
        "01711000002",
        Language.EN,
        "Karim Fashion House",
        [
            ("Classic Panjabi", "1299", None, ["Premium cotton", "Regular fit"]),
            ("Eid Panjabi", "1899", None, ["Embroidered collar", "Soft fabric"]),
        ],
        "active",
    ),
    DemoUser(
        "nusrat@demo.adbanao.test",
        "Nusrat Jahan",
        "Nusrat Beauty Corner",
        "01711000003",
        Language.EN,
        "Nusrat Beauty Corner",
        [("Rose Face Lotion", "650", "200ml", ["Light on skin", "Rose scent"])],
        "newcomer",
    ),
    DemoUser(
        "sabbir@demo.adbanao.test",
        "Sabbir Ahmed",
        "Sabbir Gadgets",
        "01711000004",
        Language.EN,
        "Sabbir Gadgets",
        [("Wireless Earbuds", "1450", None, ["20 hour battery"])],
        "suspended",
    ),
]


def _ev(db: Session, kind: str, user: User, days_ago: float, detail: str = "") -> None:
    activity.record(db, DomainEvent(kind, user.id, detail), occurred_at=utcnow() - timedelta(days=days_ago))


def _content_ev(db: Session, kind: str, thing: Brand | Product, days_ago: float, detail: str = "") -> None:
    """A line about a brand or a product; its name is the detail unless another is given."""
    db.flush()  # gives a new one its public id
    owner_id = db.get_one(Workspace, thing.workspace_id).created_by
    subject_type = SubjectType.BRAND if isinstance(thing, Brand) else SubjectType.PRODUCT
    subject = Subject(subject_type, thing.public_id)
    event = DomainEvent(kind, owner_id, detail or thing.name, workspace_id=thing.workspace_id, subject=subject)
    activity.record(db, event, occurred_at=utcnow() - timedelta(days=days_ago))


def _make_user(db: Session, account: DemoUser, days_ago: float) -> User:
    user = User(
        email=account.email,
        password_hash=hash_password(DEMO_PASSWORD),
        display_name=account.name,
        business_name=account.business,
        phone=account.phone,
        language=account.language,
        email_verified_at=utcnow(),  # demo accounts have made-up addresses, so they are never asked for a code
        created_at=utcnow() - timedelta(days=days_ago),
    )
    db.add(user)
    db.flush()
    _ev(db, events.SIGNUP, user, days_ago)
    return user


def seed_demo(db: Session) -> int:
    """Creates the demo accounts that are missing. Returns how many were created."""
    created = 0
    existing = set(db.scalars(select(User.email)))

    for account in _USERS:
        email, brand_name, products, story = account.email, account.brand_name, account.products, account.story
        if email in existing:
            continue
        days = {"active": 12, "newcomer": 2, "suspended": 9}[story]
        user = _make_user(db, account, days)
        created += 1

        workspace_id = WorkspaceRepository(db).open(user).workspace_id
        brand = Brand(
            workspace_id=workspace_id,
            name=brand_name,
            created_at=utcnow() - timedelta(days=days - 0.1),
        )
        db.add(brand)
        db.flush()
        _content_ev(db, events.BRAND_CREATED, brand, days - 0.1)
        made = []
        for i, (pname, price, unit, features) in enumerate(products):
            product = Product(
                workspace_id=workspace_id,
                brand_id=brand.id,
                name=pname,
                price=Decimal(price),
                unit=unit,
                key_features=features,
                created_at=utcnow() - timedelta(days=days - 0.2 - i * 0.3),
            )
            db.add(product)
            made.append(product)
            _content_ev(db, events.PRODUCT_CREATED, product, days - 0.2 - i * 0.3)
        db.flush()

        if story == "active":
            for d in (days - 1, days - 3, days - 5, 2, 1, 0.2):
                _ev(db, events.LOGIN, user, max(d, 0.05))
            _ev(db, events.LOGIN_FAILED, user, days - 2, "wrong password")
            _ev(db, events.PROFILE_UPDATED, user, days - 1.2, "phone, business name")
            _content_ev(db, events.PRODUCT_UPDATED, made[0], days - 4)
            _ev(db, events.LOGOUT, user, days - 1.1)
            if len(made) > 1:
                made[1].is_archived = True
                _content_ev(db, events.PRODUCT_ARCHIVED, made[1], 3)
                made[1].is_archived = False
                _content_ev(db, events.PRODUCT_RESTORED, made[1], 2.9)
            if email.startswith("karim"):
                _ev(db, events.PASSWORD_CHANGED, user, 6)
                _content_ev(db, events.BRAND_UPDATED, brand, 5, "tone notes")
        elif story == "newcomer":
            _ev(db, events.LOGIN, user, 1.5)
            _ev(db, events.PROFILE_UPDATED, user, 1.4, "phone")
        elif story == "suspended":
            _ev(db, events.LOGIN, user, days - 1)
            user.is_active = False
            _ev(db, events.ADMIN_SUSPENDED, user, 4, "demo: shows what a suspended user cannot do")
            _ev(db, events.LOGIN_BLOCKED, user, 3, "right password, account suspended")
            _ev(db, events.LOGIN_BLOCKED, user, 1, "right password, account suspended")

    # An earlier version made a public demo admin. Switch that account off if it is still there.
    old = db.scalar(select(User).where(User.email == "admin@demo.adbanao.test"))
    if old is not None and (old.role == Role.ADMIN or old.is_active):
        old.role, old.is_active, old.admin_secret_hash = Role.USER, False, None
        old.password_hash = hash_password(secrets.token_urlsafe(24))

    db.commit()
    return created
