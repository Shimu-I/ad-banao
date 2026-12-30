"""The P3-03 revisions (0030-0033): one workspace per account on a database that already holds rows, and back."""

import threading

import pytest
from sqlalchemy import column, create_engine, func, inspect, literal_column, select, table, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.db.models import Ad, Brand, Product, User, Workspace, WorkspaceMember
from app.db.session import Base, make_engine, make_sessionmaker
from app.repositories import WorkspaceRepository
from app.services.ad_versions import VersionContent, add_version
from tests.integration.test_migrations import LAST_WITH_OLD_COLUMNS, _config, db_url  # noqa: F401  (db_url is a fixture)

BEFORE = "0029"
DAY = "2026-01-01 00:00:00.000000"
OLD = {
    "users": ("id", "email", "display_name", "updated_at"),
    "brands": ("id", "user_id", "name", "updated_at"),
    "products": ("id", "brand_id", "name", "updated_at"),
    "ads": ("id", "product_id", "headline", "updated_at"),
}


def _users(conn, *names):
    for name in names:
        conn.execute(
            text(
                "insert into users (email, display_name, business_name, phone, language, created_at, updated_at) "
                "values (:email, :name, :business, '01711000001', 'bn', :day, :day)"
            ),
            {"email": f"{name}@example.com", "name": name, "business": "Rina's" if name == "rina" else "", "day": DAY},
        )


def _brand(conn, user_id, name):
    """A brand with a product and an ad, as the code before P3-03 writes them: nothing names a workspace."""
    values = {"user": user_id, "name": name, "day": DAY}
    conn.execute(
        text(
            "insert into brands (user_id, name, primary_colors, secondary_colors, fonts, is_archived, created_at, "
            "updated_at) values (:user, :name, '[]', '[]', '[]', false, :day, :day)"
        ),
        values,
    )
    conn.execute(
        text(
            "insert into products (brand_id, name, currency, specs, allowed_claims, key_features, is_archived, "
            "created_at, updated_at) select max(id), :name, 'BDT', '{}', '[]', '[]', false, :day, :day from brands"
        ),
        {"name": name, "day": DAY},
    )
    conn.execute(
        text(
            "insert into ads (product_id, headline, language, status, created_at, updated_at) "
            "select max(id), :name, 'en', 'draft', :day, :day from products"
        ),
        {"name": name, "day": DAY},
    )


def _brand_of_today(session, user_id, name):
    """The same, as the code since P3-11 writes them."""
    home = WorkspaceRepository(session).own(user_id).workspace_id
    brand = Brand(workspace_id=home, name=name)
    ad = Ad(workspace_id=home, product=Product(workspace_id=home, brand=brand, name=name))
    session.add(ad)
    session.flush()
    add_version(ad, user_id, VersionContent(None, None, None, None))


def _old_rows(engine):
    with engine.connect() as conn:
        return {
            name: conn.execute(select(*map(column, columns)).select_from(table(name)).order_by(column("id"))).all()
            for name, columns in OLD.items()
        }


def _owners(engine):
    """Whose workspace each brand, product and ad is in, by the name of the row."""
    with make_sessionmaker(engine)() as session:
        return {
            model.__tablename__: dict(
                session.execute(
                    select(name, User.email)
                    .select_from(model)
                    .join(WorkspaceMember, WorkspaceMember.workspace_id == model.workspace_id)
                    .join(User, User.id == WorkspaceMember.user_id)
                    .where(WorkspaceMember.role == "owner")
                ).all()
            )
            for model, name in ((Brand, Brand.name), (Product, Product.name), (Ad, literal_column("ads.headline")))
        }


@pytest.mark.tc("IT-DB-003", "LINT-DB-012")
def test_each_account_gets_its_workspace_and_everything_goes_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        _users(conn, "rina", "karim", "nusrat")
        for user_id, name in ((1, "Pickles"), (1, "Jam"), (2, "Panjabi")):
            _brand(conn, user_id, name)
    before = _old_rows(engine)

    for revision in ("0030", "0031", "0032", "0033"):
        command.upgrade(config, revision)
        command.downgrade(config, "-1")
        command.upgrade(config, revision)
        assert _old_rows(engine) == before, revision  # updated_at too: this is not a change of the row

    expected = {"Pickles": "rina@example.com", "Jam": "rina@example.com", "Panjabi": "karim@example.com"}
    assert _owners(engine) == dict.fromkeys(("brands", "products", "ads"), expected)
    with make_sessionmaker(engine)() as session:
        workspaces = session.scalars(select(Workspace).order_by(Workspace.id)).all()
        assert [(one.name, one.phone, one.default_locale, one.created_by) for one in workspaces] == [
            ("Rina's", "01711000001", "bn", 1),
            ("karim", "01711000001", "bn", 2),
            ("nusrat", "01711000001", "bn", 3),
        ]
        assert len({one.slug for one in workspaces} | {one.public_id for one in workspaces}) == 6
        assert session.scalar(select(func.count()).select_from(WorkspaceMember)) == 3

    command.downgrade(config, BEFORE)
    assert _old_rows(engine) == before
    assert not {"workspaces", "workspace_members"} & set(inspect(engine).get_table_names())
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
def test_the_backfill_works_in_batches_and_can_run_again(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        _users(conn, *(f"user{number}" for number in range(1001)))  # one more than a batch
        _brand(conn, 1001, "Last")

    command.upgrade(config, "0032")
    command.stamp(config, "0031")
    command.upgrade(config, LAST_WITH_OLD_COLUMNS)

    with make_sessionmaker(engine)() as session:
        assert session.scalar(select(func.count(func.distinct(WorkspaceMember.user_id)))) == 1001
        assert session.scalar(select(func.count(Workspace.id))) == 1001
    assert _owners(engine)["ads"] == {"Last": "user1000@example.com"}
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
def test_rows_of_the_previous_code_land_in_their_owners_workspace(db_url):  # noqa: F811
    engine = make_engine(db_url)  # foreign keys are enforced, as in the app
    command.upgrade(_config(db_url), LAST_WITH_OLD_COLUMNS)

    with engine.begin() as conn:
        _users(conn, "rina", "karim")
        for user_id, name in ((1, "Pickles"), (2, "Panjabi"), (1, "Jam")):
            _brand(conn, user_id, name)

    expected = {"Pickles": "rina@example.com", "Jam": "rina@example.com", "Panjabi": "karim@example.com"}
    assert _owners(engine) == dict.fromkeys(("brands", "products", "ads"), expected)
    with make_sessionmaker(engine)() as session:
        assert session.scalar(select(func.count(Workspace.id))) == 2
    engine.dispose()


@pytest.mark.tc("IT-DB-006")
@pytest.mark.parametrize("built_by", ["migrations", "models"])
def test_a_link_into_another_workspace_is_refused(db_url, built_by):  # noqa: F811
    engine = make_engine(db_url)
    if built_by == "migrations":
        command.upgrade(_config(db_url), "head")
    else:
        Base.metadata.create_all(engine)
    with engine.begin() as conn:
        _users(conn, "rina", "karim")
    with make_sessionmaker(engine)() as session:
        for user_id, name in ((1, "Pickles"), (2, "Panjabi")):
            _brand_of_today(session, user_id, name)
        session.commit()

    for statement in (
        "update products set brand_id = 2 where id = 1",
        "update ads set product_id = 2 where id = 1",
        "update brands set workspace_id = 2 where id = 1",
        "update brands set workspace_id = null where id = 1",
    ):
        with pytest.raises(IntegrityError), engine.begin() as conn:
            conn.execute(text(statement))
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
@pytest.mark.parametrize("db_url", ["postgres"], indirect=True)
def test_two_first_requests_at_the_same_moment_open_one_workspace(db_url):  # noqa: F811
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    sessions = make_sessionmaker(engine)
    with engine.begin() as conn:
        _users(conn, "rina")
    found = []

    def second_request():
        with sessions() as session:
            found.append(WorkspaceRepository(session).own(1).workspace_id)
            session.commit()

    with sessions() as first:
        found.append(WorkspaceRepository(first).own(1).workspace_id)
        waiting = threading.Thread(target=second_request)
        waiting.start()
        waiting.join(timeout=0.5)
        assert waiting.is_alive()  # it waits for the first one instead of opening another
        first.commit()
        waiting.join(timeout=10)

    assert len(found) == 2
    assert len(set(found)) == 1
    engine.dispose()
