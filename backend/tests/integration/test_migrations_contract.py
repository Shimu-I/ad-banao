"""The P3-11 revisions (0051-0053): the old columns and tables go, nothing else does, and a downgrade makes them again.

No catalogue case names them; they carry the general migration cases (IT-DB-001 to 003).
"""

import json

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.db.models import Ad, Brand, User
from app.db.session import make_engine, make_sessionmaker
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)

BEFORE = "0050"
DAY = "2026-01-01 00:00:00.000000"
SCENE = {"size": "ig", "headline": "তাজা চা", "tagline": "Every morning", "description": "Leaf", "language": "bn",
         "template": "sunset"}  # fmt: skip
GONE = {
    "users": {
        "password_hash", "admin_secret_hash", "role", "is_active", "avatar_path", "email_code_hash",
        "email_code_expires_at", "email_code_sent_at", "email_code_tries",
    },
    "user_sessions": {"admin_verified"},
    "one_time_codes": {"used_at", "created_at"},
    "brands": {"user_id", "logo_path", "primary_colors", "secondary_colors", "is_archived"},
    "products": {
        "image_path", "image_sha256", "original_price", "specs", "allowed_claims", "key_features", "is_archived",
    },
    "ads": {
        "headline", "caption", "description", "language", "template_name", "status", "rendered_image_path", "scene",
        "content_hash", "approved_content_hash", "approved_at",
    },
}  # fmt: skip
GONE_TABLES = {"activity_events", "verification_reports", "verification_checks"}


def _run(conn, statement, **values):
    conn.execute(text(statement), {"day": DAY} | values)


def _ad(conn, number, scene):
    _run(conn, "insert into ads (id, product_id, current_version_id, headline, language, created_at, updated_at) "
         "values (:n, 1, :n, 'Old words', 'en', :day, :day)", n=number)  # fmt: skip
    _run(conn, "insert into ad_versions (id, workspace_id, ad_id, version_no, scene, scene_schema_version, "
         "content_hash, copy_source, created_by, created_at) values (:n, 1, :n, 1, :scene, 1, 'hash', 'you', 1, :day)",
         n=number, scene=None if scene is None else json.dumps(scene))  # fmt: skip
    if conn.dialect.name == "postgresql":
        conn.execute(text("select setval(pg_get_serial_sequence('ads', 'id'), 100)"))
        conn.execute(text("select setval(pg_get_serial_sequence('ad_versions', 'id'), 100)"))


def _fill(engine):
    with engine.begin() as conn:
        _run(conn, "insert into users (email, password_hash, display_name, language, created_at, updated_at) "
             "values ('rina@example.com', 'hash-of-rina', 'Rina', 'bn', :day, :day)")  # fmt: skip
        _run(conn, "insert into user_credentials (user_id, password_hash, changed_at) values (1, 'new-hash', :day)")
        _run(conn, "insert into one_time_codes (user_id, purpose, token_hash, expires_at, sent_at) "
             "values (1, 'email_verify', 't', :day, :day)")  # fmt: skip
        _run(conn, "insert into brands (user_id, name, fonts, created_at, updated_at) "
             "values (1, 'Shonar', '[]', :day, :day)")  # fmt: skip
        _run(conn, "insert into brand_colors (brand_id, role, position, hex) values (1, 'primary', 0, '#aabbcc')")
        _run(conn, "insert into products (brand_id, name, currency, price, created_at, updated_at) "
             "values (1, 'Tea', 'BDT', 120, :day, :day)")  # fmt: skip
        _ad(conn, 1, SCENE)
        _run(conn, "insert into verification_runs (ad_version_id, ruleset_version, outcome, started_at, finished_at) "
             "values (1, 1, 'verified', :day, :day)")  # fmt: skip
        _run(conn, "insert into activity_events (user_id, event_type, created_at) values (1, 'login', :day)")
        _run(conn, "insert into audit_events (actor_user_id, action, occurred_at) values (1, 'login', :day)")


def _schema(engine):
    """Everything a table is made of, except the order of its columns."""
    seen = inspect(engine)
    return {
        table: {
            "columns": {c["name"]: (str(c["type"]), c["nullable"], c["default"]) for c in seen.get_columns(table)},
            "indexes": {i["name"]: (i["column_names"], bool(i["unique"])) for i in seen.get_indexes(table)},
            "links": {
                f["name"]: (f["constrained_columns"], f["referred_table"], f["referred_columns"], f["options"])
                for f in seen.get_foreign_keys(table)
            },
            "unique": {u["name"]: u["column_names"] for u in seen.get_unique_constraints(table)},
            "checks": sorted(c["sqltext"] for c in seen.get_check_constraints(table)),
        }
        for table in seen.get_table_names()
    }


def _triggers(engine):
    sqlite = "select name, tbl_name from sqlite_master where type = 'trigger'"
    postgresql = "select tgname, tgrelid::regclass::text from pg_trigger where not tgisinternal"
    with engine.connect() as conn:
        return {tuple(row) for row in conn.execute(text(sqlite if engine.dialect.name == "sqlite" else postgresql))}


@pytest.fixture
def filled(db_url):  # noqa: F811
    """A database at 0050 with one of everything."""
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    _fill(engine)
    yield config, engine
    engine.dispose()


@pytest.mark.tc("IT-DB-003", "IT-DB-011")
def test_the_old_columns_and_tables_go_and_everything_else_stays(filled):
    config, engine = filled
    before, triggers = _schema(engine), _triggers(engine)

    command.upgrade(config, "0053")

    after = _schema(engine)
    assert set(before) - set(after) == GONE_TABLES
    dropped = {table: set(before[table]["columns"]) - set(after[table]["columns"]) for table in after}
    assert {table: names for table, names in dropped.items() if names} == GONE
    assert triggers - _triggers(engine) == {(f"trg_{t}_set_workspace", t) for t in ("brands", "products", "ads")}
    for table, made_of in after.items():
        lost = {name: set(before[table][name]) - set(made_of[name]) for name in ("indexes", "links", "unique")}
        wanted = {"indexes": {"ix_brands_user_id"}, "links": {"fk_brands_user_id_users"}} if table == "brands" else {}
        assert {name: gone for name, gone in lost.items() if gone} == wanted, table
        assert made_of["checks"] == before[table]["checks"], table
    assert after["ads"]["columns"]["current_version_id"][1] is False

    command.upgrade(config, "head")  # the models know the newest schema only
    with make_sessionmaker(engine)() as session:
        user, brand, ad = session.get_one(User, 1), session.get_one(Brand, 1), session.get_one(Ad, 1)
        assert (user.password_hash, user.email) == ("new-hash", "rina@example.com")
        assert (brand.workspace_id, brand.primary_colors) == (1, ["#AABBCC"])
        assert (ad.scene, ad.status, ad.product.price) == (SCENE, "verified", 120)
        assert ad.updated_at.isoformat().startswith("2026-01-01T00:00:00")


@pytest.mark.tc("IT-DB-001", "IT-DB-003", "IT-DB-011")
def test_a_downgrade_makes_the_same_tables_again_and_fills_what_that_code_reads(filled):
    config, engine = filled
    before, triggers = _schema(engine), _triggers(engine)
    command.upgrade(config, "head")

    command.downgrade(config, BEFORE)

    assert _schema(engine) == before
    assert _triggers(engine) == triggers
    with engine.connect() as conn:
        if engine.dialect.name == "postgresql":
            closed = conn.scalars(text("select relname from pg_class where relrowsecurity"))
            assert set(closed) >= GONE_TABLES  # else Supabase's public roles could read them
        assert conn.scalar(text("select user_id from brands")) == 1
        words = conn.execute(text("select headline, caption, description, language, template_name from ads")).one()
        assert tuple(words) == ("তাজা চা", "Every morning", "Leaf", "bn", "sunset")
        assert str(conn.scalar(text("select updated_at from ads"))).startswith("2026-01-01 00:00:00")
        assert str(conn.scalar(text("select updated_at from brands"))).startswith("2026-01-01 00:00:00")

    command.upgrade(config, "head")
    assert GONE_TABLES.isdisjoint(inspect(engine).get_table_names())


@pytest.mark.tc("IT-DB-003")
def test_the_older_downgrades_fill_the_columns_that_came_back(filled):
    config, engine = filled
    command.upgrade(config, "head")

    command.downgrade(config, "0028")

    with engine.connect() as conn:
        assert tuple(conn.execute(text("select password_hash, role, is_active from users")).one()) == (
            "new-hash", "user", True,
        )  # fmt: skip
        colors = conn.scalar(text("select primary_colors from brands"))
        assert (json.loads(colors) if isinstance(colors, str) else colors) == ["#AABBCC"]
        assert tuple(conn.execute(text("select headline, status, content_hash from ads")).one()) == (
            "তাজা চা", "verified", "hash",
        )  # fmt: skip
        assert conn.scalar(text("select count(*) from verification_reports")) == 1
        assert conn.scalar(text("select count(*) from activity_events")) == 1


@pytest.mark.tc("IT-DB-003", "IT-DB-011")
@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("delete from user_credentials", "1 accounts have a password"),
        ("update ads set current_version_id = null", "1 ads have no version"),
        ("update ad_versions set scene = null", "1 ads have words"),
    ],
)
def test_the_migration_stops_before_something_is_lost(filled, change, message):
    config, engine = filled
    with engine.begin() as conn:
        conn.execute(text(change))

    with pytest.raises(RuntimeError, match=message):
        command.upgrade(config, "head")

    with engine.connect() as conn:
        assert conn.scalar(text("select headline from ads")) == "Old words"


@pytest.mark.tc("IT-DB-004")
def test_an_ad_without_a_version_cannot_be_stored(filled):
    config, engine = filled
    command.upgrade(config, "head")

    with make_sessionmaker(engine)() as session:
        session.add(Ad(workspace_id=1, product_id=1))
        session.flush()  # allowed until the commit: an ad and its first version need each other
        with pytest.raises(IntegrityError):
            session.commit()
