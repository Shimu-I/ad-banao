"""The P3-01 revisions (0016-0023) on a database that already holds rows, up, down and up again."""

import json
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import column, create_engine, func, inspect, select, table, text, update

from alembic import command
from app.db.models import Ad, Brand, Job, Product, User
from app.db.session import Base, make_engine, make_sessionmaker
from app.repositories import WorkspaceRepository
from app.services.ad_versions import VersionContent, add_version
from tests.integration.test_migrations import LAST_WITH_OLD_COLUMNS, _config, db_url  # noqa: F401  (db_url is a fixture)

BEFORE = "0015"
PUBLIC = ("users", "brands", "products", "ads")
DAY = "2026-01-01 00:00:00.000000"
SCENE = {"headline": "চা", "price": "৳285", "layout": {"price": {"x": 12.5}}}


def _fill(engine, users=3):
    """Rows as the code before P3-01 wrote them: no public id, every timestamp given."""
    with engine.begin() as conn:
        for number in range(1, users + 1):
            conn.execute(
                text(
                    "insert into users (email, password_hash, display_name, language, created_at, updated_at) "
                    "values (:email, 'x', 'Old', 'en', :day, :day)"
                ),
                {"email": f"old{number}@example.com", "day": DAY},
            )
        conn.execute(
            text(
                "insert into brands (user_id, name, primary_colors, secondary_colors, fonts, is_archived, created_at, "
                "updated_at) values (1, 'Old', '[\"#112233\"]', '[]', '[]', false, :day, :day)"
            ),
            {"day": DAY},
        )
        conn.execute(
            text(
                "insert into products (brand_id, name, currency, specs, allowed_claims, key_features, is_archived, "
                "created_at, updated_at) values (1, 'Tea', 'BDT', '{}', '[]', '[]', false, :day, :day)"
            ),
            {"day": DAY},
        )
        conn.execute(
            text(
                "insert into ads (product_id, language, status, scene, created_at, updated_at) "
                "values (1, 'en', 'draft', :scene, :day, :day)"
            ),
            {"scene": json.dumps(SCENE), "day": DAY},
        )


def _fill_today(engine):
    """The same rows as the code since P3-11 writes them; every timestamp given too."""
    day = datetime.fromisoformat(DAY).replace(tzinfo=UTC)
    with make_sessionmaker(engine)() as session:
        given = {"created_at": day, "updated_at": day}
        for number in range(1, 4):
            session.add(User(email=f"old{number}@example.com", display_name="Old", **given))
            session.flush()
        home = WorkspaceRepository(session).own(1).workspace_id
        brand = Brand(workspace_id=home, name="Old", **given)
        product = Product(workspace_id=home, brand=brand, name="Tea", **given)
        ad = Ad(workspace_id=home, product=product, **given)
        session.add(ad)
        session.flush()
        add_version(ad, 1, VersionContent(SCENE, None, None, None))
        ad.updated_at = day
        session.commit()


def _rows(engine):
    """How many rows each table has, and the oldest updated_at (a migration must not count as a change)."""
    with engine.connect() as conn:
        return {
            name: (
                conn.scalar(select(func.count()).select_from(table(name))),
                str(conn.scalar(select(func.min(column("updated_at"))).select_from(table(name))))[:19],
            )
            for name in PUBLIC
        }


def _names(engine):
    """Every constraint name of every table, as the database holds it."""
    found = set()
    inspector = inspect(engine)
    for name in set(Base.metadata.tables) & set(inspector.get_table_names()):
        found.add((name, inspector.get_pk_constraint(name)["name"]))
        for read in (inspector.get_foreign_keys, inspector.get_unique_constraints, inspector.get_check_constraints):
            found |= {(name, constraint["name"]) for constraint in read(name)}
    return found


@pytest.mark.tc("IT-DB-003", "LINT-DB-012")
def test_each_revision_goes_up_down_and_up_and_keeps_the_rows(db_url):  # noqa: F811
    config = _config(db_url)
    command.upgrade(config, BEFORE)
    engine = create_engine(db_url)
    _fill(engine)
    before = _rows(engine)

    for revision in ("0016", "0017", "0018", "0019", "0020", "0021", "0022", "0023"):
        command.upgrade(config, revision)
        command.downgrade(config, "-1")
        command.upgrade(config, revision)
        assert _rows(engine) == before, revision

    command.upgrade(config, "head")  # the models know the newest schema only
    with make_sessionmaker(make_engine(db_url))() as session:
        assert session.get(Brand, 1).primary_colors == ["#112233"]
        assert session.get(Brand, 1).products[0].ads[0].scene == SCENE
        session.get_bind().dispose()
    command.downgrade(config, BEFORE)
    assert _rows(engine) == before
    assert "public_id" not in {c["name"] for c in inspect(engine).get_columns("users")}
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
def test_every_old_row_gets_its_own_public_id_in_batches(db_url):  # noqa: F811
    config = _config(db_url)
    command.upgrade(config, BEFORE)
    engine = create_engine(db_url)
    _fill(engine, users=1001)  # one more than a batch

    command.upgrade(config, "0020")
    with engine.connect() as conn:
        first = [str(value) for value in conn.execute(text("select public_id from users order by id")).scalars()]
    command.stamp(config, "0019")
    command.upgrade(config, "head")  # the backfill runs a second time and changes nothing

    with engine.connect() as conn:
        second = [str(value) for value in conn.execute(text("select public_id from users order by id")).scalars()]
    assert len(set(first)) == 1001
    assert {uuid.UUID(value).version for value in first} == {7}
    assert second == first
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
def test_the_previous_code_can_still_insert_after_the_migration(db_url):  # noqa: F811
    command.upgrade(_config(db_url), LAST_WITH_OLD_COLUMNS)
    engine = create_engine(db_url)

    _fill(engine)

    with make_sessionmaker(make_engine(db_url))() as session:
        ids = [user.public_id for user in session.query(User)]
        session.get_bind().dispose()
    assert len({*ids, None}) == 4
    engine.dispose()


@pytest.mark.tc("IT-DB-003", "LINT-DB-013")
@pytest.mark.parametrize("db_url", ["postgres"], indirect=True)
@pytest.mark.parametrize("old_names", [False, True])
def test_old_and_new_databases_end_with_the_names_of_the_models(db_url, old_names):  # noqa: F811
    config = _config(db_url)
    engine = create_engine(db_url)
    command.upgrade(config, "0016")
    if old_names:  # the downgrade gives PostgreSQL's own names, which databases made before P3-01 have
        command.downgrade(config, BEFORE)
        assert ("users", "users_pkey") in _names(engine)
        assert ("user_sessions", "user_sessions_user_id_fkey") in _names(engine)
        assert ("user_sessions", "user_sessions_token_hash_key") in _names(engine)
        assert ("jobs", "ck_jobs_status") in _names(engine)
    command.upgrade(config, "head")
    migrated = _names(engine)

    command.downgrade(config, "base")
    Base.metadata.create_all(engine)

    assert migrated == _names(engine)
    engine.dispose()


@pytest.mark.tc("IT-DB-008")
@pytest.mark.parametrize("db_url", ["postgres"], indirect=True)
@pytest.mark.parametrize("built_by", ["migrations", "models"])
def test_a_raw_update_advances_updated_at_and_a_given_time_is_kept(db_url, built_by):  # noqa: F811
    engine = create_engine(db_url)
    if built_by == "migrations":
        command.upgrade(_config(db_url), "head")
    else:
        Base.metadata.create_all(engine)
        Base.metadata.create_all(engine)  # an app start on existing tables adds nothing twice
    _fill_today(engine)

    with engine.begin() as conn:
        for name in PUBLIC:
            made, changed = column("created_at"), column("updated_at")
            touch = update(table(name, column("id"), made, changed)).where(column("id") == 1).values(id=column("id"))
            assert conn.scalar(touch.returning(changed > made)) is True, name
        given = text("update users set updated_at = '2030-01-01Z' where id = 2 returning updated_at = '2030-01-01Z'")
        assert conn.execute(given).scalar() is True
        assert conn.execute(text("select updated_at = created_at from users where id = 3")).scalar() is True
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
@pytest.mark.parametrize("db_url", ["postgres"], indirect=True)
def test_ids_go_past_32_bits_and_an_empty_job_result_stays_null(db_url):  # noqa: F811
    command.upgrade(_config(db_url), "head")
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(text("select setval(pg_get_serial_sequence('users', 'id'), 3000000000)"))

    with make_sessionmaker(engine)() as session:
        user = User(email="big@example.com", password_hash="x", display_name="Big")
        session.add(user)
        session.flush()
        session.add(Job(user_id=user.id, kind="ad.render", payload={"ad_id": 1}))
        session.commit()
        assert user.id == 3_000_000_001
        assert session.execute(text("select result is null from jobs")).scalar() is True
    engine.dispose()
