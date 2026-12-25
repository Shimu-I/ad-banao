"""The P3-02 revisions (0024-0029): the identity split on accounts that already exist, and back."""

import pytest
from sqlalchemy import column, create_engine, delete, func, inspect, select, table, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.db.models import AdminFactor, User, UserCredential
from app.db.session import Base, make_engine, make_sessionmaker
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)

BEFORE = "0023"
DAY = "2026-01-01 00:00:00.000000"
LATER = "2026-01-02 00:00:00.000000"
OLD_COLUMNS = ("password_hash", "admin_secret_hash", "role", "is_active", "updated_at")


def _account(conn, email, **values):
    row = {
        "email": email, "password_hash": f"hash of {email}", "admin_secret_hash": None, "role": "user",
        "is_active": True, "email_code_hash": None, "email_code_sent_at": None, "email_code_tries": 0, **values,
    }  # fmt: skip
    names = ", ".join(row)
    values = ", ".join(f":{name}" for name in row)
    insert = f"insert into users ({names}, display_name, language, created_at, updated_at) "
    conn.execute(text(f"{insert} values ({values}, 'Old', 'en', :day, :day)"), {**row, "day": DAY})


def _fill(engine):
    """Three accounts as the code before P3-02 wrote them: a seller, an admin and a suspended one."""
    with engine.begin() as conn:
        _account(conn, "rina.k@gmail.com", email_code_hash="digest", email_code_sent_at=LATER, email_code_tries=3)
        _account(conn, "boss@example.com", role="admin", admin_secret_hash="hash of the word")
        _account(conn, "rinak+shop@gmail.com", is_active=False)
        for user_id, verified in ((1, False), (2, True)):
            conn.execute(
                text(
                    "insert into user_sessions (user_id, token_hash, created_at, expires_at, admin_verified) "
                    "values (:id, :token, :day, '2030-01-01 00:00:00.000000', :verified)"
                ),
                {"id": user_id, "token": f"t{user_id}", "day": DAY, "verified": verified},
            )
        for token, made, used in (("first", DAY, LATER), ("second", LATER, None)):
            conn.execute(
                text(
                    "insert into one_time_codes (user_id, purpose, token_hash, expires_at, used_at, created_at) "
                    "values (1, 'email_verify', :token, '2030-01-01 00:00:00.000000', :used, :made)"
                ),
                {"token": token, "used": used, "made": made},
            )


def _old_values(engine):
    users = table("users", column("id"), *(column(name) for name in OLD_COLUMNS))
    with engine.connect() as conn:
        return [tuple(row) for row in conn.execute(select(*users.c).order_by(users.c.id))]


@pytest.mark.tc("IT-DB-003", "LINT-DB-012")
def test_the_identity_split_copies_every_account_and_goes_back(db_url):  # noqa: F811
    config = _config(db_url)
    command.upgrade(config, BEFORE)
    engine = create_engine(db_url)
    _fill(engine)
    before = _old_values(engine)

    for revision in ("0024", "0025", "0026", "0027", "0028", "0029"):
        command.upgrade(config, revision)
        command.downgrade(config, "-1")
        command.upgrade(config, revision)
        assert _old_values(engine) == before, revision

    command.upgrade(config, "head")  # the models know the newest schema only
    app_engine = make_engine(db_url)
    with make_sessionmaker(app_engine)() as session:
        rina, boss, shop = session.scalars(select(User).order_by(User.id))
        assert [user.password_hash for user in (rina, boss, shop)] == [row[1] for row in before]
        assert (rina.role, boss.role, shop.role) == ("user", "admin", "user")
        assert (rina.is_active, boss.is_active, shop.is_active) == (True, True, False)
        assert (rina.admin_secret_hash, boss.admin_secret_hash) == (None, "hash of the word")
        assert (rina.canonical_email, shop.canonical_email) == ("rinak@gmail.com", None)  # the older one keeps it
        assert (rina.sessions[0].admin_verified, boss.sessions[0].admin_verified) == (False, True)
        shop.password_hash, shop.is_active, boss.admin_secret_hash = "new hash", True, None
        rina.role = "admin"
        session.commit()
    app_engine.dispose()
    with engine.connect() as conn:
        codes = conn.execute(
            text("select token_hash, code_hash, attempts, consumed_at is null from one_time_codes order by id")
        ).all()
    assert [(row[0], row[1], row[2], bool(row[3])) for row in codes] == [
        ("first", None, 0, False),
        ("second", "digest", 3, True),
    ]

    command.downgrade(config, BEFORE)
    after = _old_values(engine)
    assert [row[1] for row in after] == ["hash of rina.k@gmail.com", "hash of boss@example.com", "new hash"]
    assert [row[2] for row in after] == [None, None, None]
    assert [(row[3], bool(row[4])) for row in after] == [("admin", True), ("admin", True), ("user", True)]
    assert "user_credentials" not in inspect(engine).get_table_names()
    engine.dispose()


@pytest.mark.tc("IT-DB-009")
@pytest.mark.parametrize("built_by", ["migrations", "models"])
def test_two_emails_that_differ_in_case_are_one(db_url, built_by):  # noqa: F811
    engine = make_engine(db_url)
    if built_by == "migrations":
        command.upgrade(_config(db_url), "head")
    else:
        Base.metadata.create_all(engine)
    sessions = make_sessionmaker(engine)

    with sessions() as session:
        session.add(User(email="A@x.co", display_name="A"))
        session.commit()
        assert session.scalar(select(User.email).where(User.email == "a@X.co")) == "A@x.co"
    with sessions() as session:
        session.add(User(email="a@x.co", display_name="a"))
        with pytest.raises(IntegrityError):
            session.commit()
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
@pytest.mark.parametrize(("name", "value"), [("platform_role", "owner"), ("status", "gone")])
def test_the_database_refuses_an_unknown_role_or_status(db_url, name, value):  # noqa: F811
    command.upgrade(_config(db_url), "head")
    engine = make_engine(db_url)
    users = User.__table__

    with engine.connect() as conn, pytest.raises(IntegrityError):
        conn.execute(users.insert().values({"email": "a@x.co", "display_name": "A", "language": "en", name: value}))
    engine.dispose()


@pytest.mark.tc("REG-035")
def test_deleting_an_account_with_sql_takes_its_password_along(db_url):  # noqa: F811
    engine = make_engine(db_url)
    Base.metadata.create_all(engine)
    with make_sessionmaker(engine)() as session:
        session.add(User(email="a@x.co", password_hash="x", admin_secret_hash="y", display_name="A"))
        session.commit()
        session.execute(delete(User))
        session.commit()
        left = [session.scalar(select(func.count()).select_from(model)) for model in (UserCredential, AdminFactor)]
    assert left == [0, 0]
    engine.dispose()
