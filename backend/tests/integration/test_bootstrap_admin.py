"""The first admin comes from private settings, never from the code."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("pydantic_settings")

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.bootstrap_admin import ensure_admin
from app.db import models
from app.db.session import Base
from app.domain.security import verify_password


@pytest.fixture
def db():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def _user(db, email):
    return db.scalar(select(models.User).where(models.User.email == email))


@pytest.mark.tc("IT-ADMIN-001")
def test_creates_an_admin(db):
    assert ensure_admin(db, " Boss@Example.com ", "long-password-1", "secret-word-1") == "created"
    u = _user(db, "boss@example.com")
    assert u.role == "admin"
    assert u.is_active
    assert verify_password("long-password-1", u.password_hash)
    assert verify_password("secret-word-1", u.admin_secret_hash)


@pytest.mark.tc("IT-ADMIN-001")
def test_running_again_updates_and_does_not_duplicate(db):
    ensure_admin(db, "boss@example.com", "long-password-1", "secret-word-1")
    assert ensure_admin(db, "boss@example.com", "other-password-2", "secret-word-2") == "updated"
    assert len(list(db.scalars(select(models.User)))) == 1
    u = _user(db, "boss@example.com")
    assert verify_password("other-password-2", u.password_hash)
    assert verify_password("secret-word-2", u.admin_secret_hash)


@pytest.mark.tc("IT-ADMIN-001")
def test_promotes_an_existing_user(db):
    db.add(
        models.User(email="boss@example.com", display_name="Boss", language="en", password_hash="x", is_active=False)
    )
    db.commit()
    assert ensure_admin(db, "boss@example.com", "long-password-1", "secret-word-1") == "updated"
    u = _user(db, "boss@example.com")
    assert u.role == "admin"
    assert u.is_active


@pytest.mark.tc("IT-ADMIN-001")
@pytest.mark.parametrize(
    ("email", "pw", "word"),
    [
        ("", "long-password-1", "secret-word-1"),
        ("a@b.co", "short", "secret-word-1"),
        ("a@b.co", "long-password-1", "short"),
    ],
)
def test_missing_or_short_settings_do_nothing(db, email, pw, word):
    assert ensure_admin(db, email, pw, word) == "skipped"
    assert _user(db, email or "a@b.co") is None
