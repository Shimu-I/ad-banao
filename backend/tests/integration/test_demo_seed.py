"""The public demo accounts: created once, with history, safe to run again."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("pydantic_settings")

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import models
from app.db.session import Base
from app.demo import DEMO_PASSWORD, seed_demo
from app.domain import events
from app.domain.security import verify_password


@pytest.fixture
def db():
    # Its own throwaway database, so the demo users never mix with the other tests' data.
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def _count(db, model):
    return db.scalar(select(func.count()).select_from(model))


@pytest.mark.tc("IT-DEMO-001")
def test_creates_three_users_and_a_suspended_user_but_no_admin(db):
    assert seed_demo(db) == 4
    assert _count(db, models.User) == 4
    assert _count(db, models.Brand) == 4
    assert _count(db, models.Product) >= 5
    assert db.scalar(select(func.count()).select_from(models.User).where(models.User.role == "admin")) == 0
    suspended = db.scalar(select(models.User).where(models.User.email == "sabbir@demo.adbanao.test"))
    assert suspended.is_active is False
    rina = db.scalar(select(models.User).where(models.User.email == "rina@demo.adbanao.test"))
    assert rina.is_active
    assert verify_password(DEMO_PASSWORD, rina.password_hash)


@pytest.mark.tc("IT-DEMO-001")
def test_running_it_again_adds_nothing(db):
    seed_demo(db)
    users, events_n = _count(db, models.User), _count(db, models.AuditEvent)
    assert seed_demo(db) == 0
    assert _count(db, models.User) == users
    assert _count(db, models.AuditEvent) == events_n


@pytest.mark.tc("IT-DEMO-001")
def test_there_is_history_to_show(db):
    seed_demo(db)
    kinds = set(db.scalars(select(models.AuditEvent.action)))
    for needed in (
        events.SIGNUP,
        events.LOGIN,
        events.LOGIN_FAILED,
        events.LOGIN_BLOCKED,
        events.BRAND_CREATED,
        events.PRODUCT_CREATED,
        events.PRODUCT_ARCHIVED,
        events.PROFILE_UPDATED,
        events.ADMIN_SUSPENDED,
    ):
        assert needed in kinds, needed
    oldest = db.scalar(select(func.min(models.AuditEvent.occurred_at)))
    newest = db.scalar(select(func.max(models.AuditEvent.occurred_at)))
    assert (newest - oldest).days >= 7  # spread over days, not all at one moment


@pytest.mark.tc("IT-DEMO-001")
def test_an_existing_account_is_left_alone(db):
    seed_demo(db)
    rina = db.scalar(select(models.User).where(models.User.email == "rina@demo.adbanao.test"))
    rina.display_name = "Changed by someone"
    db.commit()
    seed_demo(db)
    db.refresh(rina)
    assert rina.display_name == "Changed by someone"


@pytest.mark.tc("IT-DEMO-001")
def test_an_old_public_demo_admin_is_switched_off(db):
    from app.domain.security import hash_password

    db.add(
        models.User(
            email="admin@demo.adbanao.test",
            display_name="Demo Admin",
            language="en",
            role="admin",
            password_hash=hash_password("Demo-pass-123"),
            admin_secret_hash=hash_password("banao-demo-secret"),
        )
    )
    db.commit()
    seed_demo(db)
    old = db.scalar(select(models.User).where(models.User.email == "admin@demo.adbanao.test"))
    assert old.role == "user"
    assert old.is_active is False
    assert old.admin_secret_hash is None
    assert not verify_password("Demo-pass-123", old.password_hash)
