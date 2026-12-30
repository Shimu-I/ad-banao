"""The P3-04 revisions (0034-0037): lists move into tables and names become unique, on rows that exist, and back."""

import json

import pytest
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.db.models import Brand, KnownCurrency, Product, ProductClaim
from app.db.session import make_engine, make_sessionmaker
from tests.integration.test_migrations import LAST_WITH_OLD_COLUMNS, _config, db_url  # noqa: F401  (db_url is a fixture)

BEFORE = "0033"
DAY = "2026-01-01 00:00:00.000000"
BRAND = {"name": "Shonar", "primary": [], "secondary": [], "archived": False}
PRODUCT = {
    "brand": 1,
    "name": "Oil",
    "price": None,
    "original": None,
    "currency": "BDT",
    "specs": {},
    "claims": [],
    "features": [],
    "archived": False,
}
SPECS = {"weight": "500 g", "pieces": 5, "organic": True}
OLD_BRANDS = "select id, name, primary_colors, secondary_colors, is_archived, updated_at from brands order by id"
OLD_PRODUCTS = (
    "select id, name, price, original_price, currency, specs, allowed_claims, key_features, is_archived, updated_at "
    "from products order by id"
)


def _add(conn, statement, defaults, rows):
    values = [defaults | row | {"day": DAY} for row in rows]
    conn.execute(
        text(statement),
        [{key: json.dumps(v) if isinstance(v, list | dict) else v for key, v in row.items()} for row in values],
    )


def _brands(conn, *rows):
    _add(
        conn,
        "insert into brands (user_id, name, primary_colors, secondary_colors, fonts, is_archived, created_at, "
        "updated_at) values (1, :name, :primary, :secondary, '[]', :archived, :day, :day)",
        BRAND,
        rows,
    )


def _products(conn, *rows):
    _add(
        conn,
        "insert into products (brand_id, name, price, original_price, currency, specs, allowed_claims, key_features, "
        "is_archived, created_at, updated_at) values (:brand, :name, :price, :original, :currency, :specs, :claims, "
        ":features, :archived, :day, :day)",
        PRODUCT,
        rows,
    )


def _old_rows(engine):
    with engine.connect() as conn:
        return [
            [
                [json.loads(v) if isinstance(v, str) and v[:1] in "[{" else v for v in row]
                for row in conn.execute(text(query))
            ]
            for query in (OLD_BRANDS, OLD_PRODUCTS)
        ]


def _prepared(url):
    """A database as the code before P3-04 left it, with one account."""
    config, engine = _config(url), make_engine(url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        conn.execute(
            text(
                "insert into users (email, display_name, language, created_at, updated_at) "
                "values ('rina@example.com', 'Rina', 'en', :day, :day)"
            ),
            {"day": DAY},
        )
    return config, engine


@pytest.mark.tc("IT-DB-003", "LINT-DB-012")
def test_the_details_move_into_their_tables_and_back(db_url):  # noqa: F811
    config, engine = _prepared(db_url)
    with engine.begin() as conn:
        _brands(
            conn,
            {"primary": ["#AABBCC", "#112233"], "secondary": ["#AABBCC"]},
            {"name": "Old", "archived": True},
        )
        _products(
            conn,
            {"price": "285.50", "original": "320.00", "specs": SPECS, "claims": ["B", "A"], "features": ["Z", "Y"]},
            {"name": "Jam", "original": "50.00", "archived": True},
        )
    before = _old_rows(engine)

    for revision in ("0034", "0035", "0036", "0037"):
        command.upgrade(config, revision)
        command.downgrade(config, "-1")
        assert _old_rows(engine) == before, revision  # updated_at too: this is not a change of the row
        command.upgrade(config, revision)

    command.upgrade(config, "head")  # the models know the newest schema only
    with make_sessionmaker(engine)() as session:
        shonar, old = session.scalars(select(Brand).order_by(Brand.id))
        oil, jam = session.scalars(select(Product).order_by(Product.id))
        assert (shonar.primary_colors, shonar.secondary_colors) == (["#AABBCC", "#112233"], ["#AABBCC"])
        assert (oil.specs, oil.allowed_claims, oil.key_features) == (SPECS, ["B", "A"], ["Z", "Y"])
        assert (str(oil.price), str(oil.original_price), str(jam.original_price)) == ("285.50", "320.00", "50.00")
        assert [row.is_archived for row in (shonar, old, oil, jam)] == [False, True, False, True]
        assert old.archived_at == old.updated_at
        assert {claim.created_by for claim in oil.claims} == {1}
        oil.key_features, oil.original_price, shonar.primary_colors, old.is_archived = ["New"], None, [], False
        session.commit()

    command.downgrade(config, BEFORE)
    (new_shonar, new_old), (new_oil, new_jam) = _old_rows(engine)
    assert (new_shonar[2], new_shonar[3], bool(new_old[4])) == ([], ["#AABBCC"], False)
    assert (new_oil[3], new_oil[7], new_oil[6]) == (None, ["New"], ["B", "A"])
    assert new_jam == before[1][1]
    assert "brand_colors" not in inspect(engine).get_table_names()
    command.upgrade(config, "head")
    engine.dispose()


@pytest.mark.tc("IT-DB-003", "REG-006")
def test_the_newer_of_two_rows_with_one_name_gets_a_number(db_url):  # noqa: F811
    config, engine = _prepared(db_url)
    names = ["Shonar", "SHONAR", "Shonar (2)", "shonar", "x" * 200, "X" * 200]
    with engine.begin() as conn:
        _brands(conn, *({"name": name} for name in names), {"archived": True})
        _products(conn, {}, {"name": "oil"}, {"brand": 2}, {"archived": True})

    command.upgrade(config, LAST_WITH_OLD_COLUMNS)

    with make_sessionmaker(engine)() as session:
        assert session.scalars(select(Brand.name).order_by(Brand.id)).all() == [
            "Shonar",
            "SHONAR (3)",
            "Shonar (2)",
            "shonar (4)",
            "x" * 200,
            "X" * 196 + " (2)",
            "Shonar",
        ]
        assert session.scalars(select(Product.name).order_by(Product.id)).all() == ["Oil", "oil (2)", "Oil", "Oil"]
    with pytest.raises(IntegrityError), engine.begin() as conn:
        _brands(conn, {"name": "sHONAR"})
    engine.dispose()


@pytest.mark.tc("IT-DB-003", "IT-DB-005")
def test_values_the_new_rules_refuse_do_not_stop_the_migration(db_url):  # noqa: F811
    config, engine = _prepared(db_url)
    with engine.begin() as conn:
        _brands(conn, {"primary": ["red", "#abc", 5, "#ABCDEF"]})
        _products(
            conn,
            {"price": "100.00", "original": "100.00", "currency": "XYZ"},
            {"name": "Jam", "price": "100.00", "original": "90.00", "specs": {"k" * 120: ["a", None]}},
        )
        conn.execute(text("update brands set secondary_colors = 'null'"))
    before = _old_rows(engine)[1]

    command.upgrade(config, LAST_WITH_OLD_COLUMNS)
    command.downgrade(config, BEFORE)
    assert [row[2:5] for row in _old_rows(engine)[1]] == [row[2:5] for row in before]
    command.upgrade(config, "head")  # the models know the newest schema only

    with make_sessionmaker(engine)() as session:
        assert session.scalars(select(Brand)).one().primary_colors == ["#AABBCC", "#ABCDEF"]
        oil, jam = session.scalars(select(Product).order_by(Product.id))
        assert (oil.original_price, jam.original_price, oil.currency) == (None, None, "XYZ")
        assert jam.specs == {"k" * 100: ["a", None]}
        assert session.scalar(select(func.count()).select_from(KnownCurrency)) == 6
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
def test_the_backfill_works_in_batches_and_can_run_again(db_url):  # noqa: F811
    config, engine = _prepared(db_url)
    with engine.begin() as conn:
        _brands(conn, {"primary": ["#112233"]})
        _products(conn, *({"name": f"P{n}", "claims": [f"Claim {n}"]} for n in range(1001)))  # one more than a batch

    command.upgrade(config, "0036")
    command.stamp(config, "0035")
    command.upgrade(config, "head")

    with make_sessionmaker(engine)() as session:
        assert session.scalar(select(func.count(ProductClaim.id))) == 1001
        assert session.scalars(select(Brand)).one().primary_colors == ["#112233"]
        assert session.get_one(Product, 1001).allowed_claims == ["Claim 1000"]
    engine.dispose()
