"""Move the lists of brands and products into their tables, and make names unique (P3-04, ADR 0027).

Works in batches and skips brands and products whose details are there already, so it can run again.

What the new rules refuse is settled here: the newer of two active rows with one name becomes "Name (2)" (the downgrade
does not undo that), and an original price that is not above the price is not carried over.

Revision ID: 0036
Revises: 0035
"""

import logging
import re
from collections.abc import Iterator, Sequence
from typing import Any

import sqlalchemy as sa

from alembic import op

revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None

BATCH = 1000
KEY_LENGTH = 100
TEXT_LENGTH = 300
CURRENCIES = (("BDT", "৳"), ("USD", "$"), ("EUR", "€"), ("GBP", "£"), ("INR", "₹"))
HEX = re.compile(r"#?([0-9a-f]{3}|[0-9a-f]{6})")
LISTS = {
    "brands": ("primary_colors", "secondary_colors"),
    "products": ("specs", "allowed_claims", "key_features"),
}
# Fixed statements by table, so that no name is ever put into SQL.
BATCHES = {
    "brands": """SELECT id, primary_colors, secondary_colors FROM brands WHERE id > :last ORDER BY id LIMIT :size""",
    "products": """SELECT p.id, p.specs, p.allowed_claims, p.key_features, b.user_id FROM products p
        JOIN brands b ON b.id = p.brand_id WHERE p.id > :last ORDER BY p.id LIMIT :size""",
}
FILLED = {
    "brand_colors": "SELECT DISTINCT brand_id FROM brand_colors WHERE brand_id BETWEEN :first AND :last",
    "product_features": "SELECT DISTINCT product_id FROM product_features WHERE product_id BETWEEN :first AND :last",
    "product_claims": "SELECT DISTINCT product_id FROM product_claims WHERE product_id BETWEEN :first AND :last",
    "product_specs": "SELECT DISTINCT product_id FROM product_specs WHERE product_id BETWEEN :first AND :last",
}
INSERTS = {
    "brand_colors": "INSERT INTO brand_colors (brand_id, role, position, hex) VALUES (:parent, :role, :place, :hex)",
    "product_features": "INSERT INTO product_features (product_id, position, text) VALUES (:parent, :place, :text)",
    "product_claims": """INSERT INTO product_claims (product_id, text, created_by, created_at)
        SELECT :parent, :text, :person, created_at FROM products WHERE id = :parent""",
    "product_specs": "INSERT INTO product_specs (product_id, key, value) VALUES (:parent, :key, :value)",
}
DUPLICATES = {
    "brands": """SELECT id, name, workspace_id AS home FROM (SELECT id, name, workspace_id,
        row_number() OVER (PARTITION BY workspace_id, lower(name) ORDER BY id) AS place
        FROM brands WHERE archived_at IS NULL) AS named WHERE place > 1 ORDER BY id""",
    "products": """SELECT id, name, brand_id AS home FROM (SELECT id, name, brand_id,
        row_number() OVER (PARTITION BY brand_id, lower(name) ORDER BY id) AS place
        FROM products WHERE archived_at IS NULL) AS named WHERE place > 1 ORDER BY id""",
}
TAKEN = {
    "brands": """SELECT 1 FROM brands WHERE workspace_id = :home AND lower(name) = lower(:name)
        AND archived_at IS NULL""",
    "products": "SELECT 1 FROM products WHERE brand_id = :home AND lower(name) = lower(:name) AND archived_at IS NULL",
}
RENAME = {
    "brands": "UPDATE brands SET name = :name WHERE id = :id",
    "products": "UPDATE products SET name = :name WHERE id = :id",
}
NAME_LENGTH = {"brands": 200, "products": 300}
ARCHIVED = (
    "UPDATE brands SET archived_at = updated_at WHERE is_archived AND archived_at IS NULL",
    "UPDATE products SET archived_at = updated_at WHERE is_archived AND archived_at IS NULL",
)
COMPARE_AT = """UPDATE products SET compare_at_price = original_price
    WHERE compare_at_price IS NULL AND (price IS NULL OR original_price > price)"""

BACK = (
    "UPDATE brands SET is_archived = (archived_at IS NOT NULL)",
    "UPDATE products SET is_archived = (archived_at IS NOT NULL)",
    # A pair the new rules refused was never carried over, so the old column still has the only copy.
    """UPDATE products SET original_price = compare_at_price
    WHERE compare_at_price IS NOT NULL OR price IS NULL OR original_price > price""",
)
SAVE = {
    "brands": "UPDATE brands SET primary_colors = :primary_colors, secondary_colors = :secondary_colors WHERE id = :id",
    "products": """UPDATE products SET specs = :specs, allowed_claims = :allowed_claims, key_features = :key_features
        WHERE id = :id""",
}
DETAILS = {
    "brand_colors": "SELECT brand_id, role, hex FROM brand_colors WHERE brand_id BETWEEN :first AND :last "
    "ORDER BY brand_id, role, position",
    "product_features": "SELECT product_id, text FROM product_features WHERE product_id BETWEEN :first AND :last "
    "ORDER BY product_id, position",
    "product_claims": "SELECT product_id, text FROM product_claims WHERE product_id BETWEEN :first AND :last "
    "ORDER BY product_id, id",
    "product_specs": "SELECT product_id, key, value FROM product_specs WHERE product_id BETWEEN :first AND :last "
    "ORDER BY product_id, key",
}

log = logging.getLogger("alembic.runtime.migration")


def _json(name: str) -> sa.BindParameter[Any]:
    return sa.bindparam(name, type_=sa.JSON())


def _updated_at_triggers(connection: sa.Connection, state: str) -> None:
    """Storing the same facts elsewhere is not a change of the row, so updated_at must stay."""
    if connection.dialect.name == "postgresql":
        for table in LISTS:
            op.execute(f"ALTER TABLE {table} {state} TRIGGER trg_{table}_set_updated_at")


def _batches(connection: sa.Connection, table: str) -> Iterator[Sequence[sa.Row[Any]]]:
    query = sa.text(BATCHES[table]).columns(**dict.fromkeys(LISTS[table], sa.JSON()))
    last = 0
    while rows := connection.execute(query, {"last": last, "size": BATCH}).all():
        yield rows
        last = rows[-1].id


def _strings(value: object) -> list[str]:
    return [one for one in value if isinstance(one, str)] if isinstance(value, list) else []


def _colors(parent: int, role: str, value: object) -> list[dict[str, Any]]:
    """The values that are colours; #abc is written out."""
    digits = [match[1] for one in _strings(value) if (match := HEX.fullmatch(one.strip().lower()))]
    full = ["".join(digit * (6 // len(one)) for digit in one) for one in digits]
    return [{"parent": parent, "role": role, "place": n, "hex": f"#{one}"} for n, one in enumerate(full)]


def _brand_details(row: sa.Row[Any]) -> dict[str, list[dict[str, Any]]]:
    colors = _colors(row.id, "primary", row.primary_colors) + _colors(row.id, "secondary", row.secondary_colors)
    return {"brand_colors": colors}


def _product_details(row: sa.Row[Any]) -> dict[str, list[dict[str, Any]]]:
    specs = {key[:KEY_LENGTH]: value for key, value in (row.specs if isinstance(row.specs, dict) else {}).items()}
    return {
        "product_features": [
            {"parent": row.id, "place": place, "text": text[:TEXT_LENGTH]}
            for place, text in enumerate(_strings(row.key_features))
        ],
        "product_claims": [
            {"parent": row.id, "text": text[:TEXT_LENGTH], "person": row.user_id}
            for text in _strings(row.allowed_claims)
        ],
        "product_specs": [{"parent": row.id, "key": key, "value": value} for key, value in specs.items()],
    }


def _insert(connection: sa.Connection, table: str, rows: list[dict[str, Any]], limits: dict[str, int]) -> None:
    done = set(connection.scalars(sa.text(FILLED[table]), limits))
    new = [row for row in rows if row["parent"] not in done]
    if new:
        statement = sa.text(INSERTS[table])
        connection.execute(statement.bindparams(_json("value")) if table == "product_specs" else statement, new)


def _fill(connection: sa.Connection) -> None:
    for table, details in (("brands", _brand_details), ("products", _product_details)):
        for rows in _batches(connection, table):
            limits = {"first": rows[0].id, "last": rows[-1].id}
            found = [details(row) for row in rows]
            for name in found[0]:
                _insert(connection, name, [one for detail in found for one in detail[name]], limits)
            log.info("%s %s to %s done", table, limits["first"], limits["last"])


def _add_currencies(connection: sa.Connection) -> None:
    """Our currencies, and any other code a product already has (a restored backup was not checked)."""
    known = set(connection.scalars(sa.text("SELECT code FROM currencies")))
    used = connection.scalars(sa.text("SELECT DISTINCT currency FROM products ORDER BY currency"))
    wanted = dict([*((code, code) for code in used), *CURRENCIES])
    new = [{"code": code, "symbol": symbol} for code, symbol in wanted.items() if code not in known]
    if new:
        statement = sa.text("INSERT INTO currencies (code, symbol, minor_units) VALUES (:code, :symbol, 2)")
        connection.execute(statement, new)


def _rename_duplicates(connection: sa.Connection, table: str) -> None:
    for row in connection.execute(sa.text(DUPLICATES[table])).all():
        number, name = 1, row.name
        while connection.scalar(sa.text(TAKEN[table]), {"home": row.home, "name": name}):
            number += 1
            suffix = f" ({number})"
            name = row.name[: NAME_LENGTH[table] - len(suffix)].rstrip() + suffix
        connection.execute(sa.text(RENAME[table]), {"id": row.id, "name": name})
        log.warning("%s %s had the name of an older one and is now number (%s)", table, row.id, number)


def upgrade() -> None:
    """Fill the tables and columns of 0034 and 0035."""
    connection = op.get_bind()
    _updated_at_triggers(connection, "DISABLE")
    _add_currencies(connection)
    for statement in (*ARCHIVED, COMPARE_AT):
        connection.execute(sa.text(statement))
    _fill(connection)
    for table in LISTS:
        _rename_duplicates(connection, table)
    _updated_at_triggers(connection, "ENABLE")


def _by_parent(connection: sa.Connection, table: str, limits: dict[str, int]) -> dict[int, list[sa.Row[Any]]]:
    query = sa.text(DETAILS[table])
    found: dict[int, list[sa.Row[Any]]] = {}
    for row in connection.execute(query.columns(value=sa.JSON()) if table == "product_specs" else query, limits):
        found.setdefault(row[0], []).append(row)
    return found


def _old_lists(connection: sa.Connection, table: str, rows: Sequence[sa.Row[Any]]) -> list[dict[str, Any]]:
    limits = {"first": rows[0].id, "last": rows[-1].id}
    if table == "brands":
        colors = _by_parent(connection, "brand_colors", limits)
        return [
            {"id": row.id}
            | {
                f"{role}_colors": [one.hex.upper() for one in colors.get(row.id, []) if one.role == role]
                for role in ("primary", "secondary")
            }
            for row in rows
        ]
    features = _by_parent(connection, "product_features", limits)
    claims = _by_parent(connection, "product_claims", limits)
    specs = _by_parent(connection, "product_specs", limits)
    return [
        {
            "id": row.id,
            "specs": {one.key: one.value for one in specs.get(row.id, [])},
            "allowed_claims": [one.text for one in claims.get(row.id, [])],
            "key_features": [one.text for one in features.get(row.id, [])],
        }
        for row in rows
    ]


def downgrade() -> None:
    """Write today's values into the old columns, for the code that reads them."""
    connection = op.get_bind()
    _updated_at_triggers(connection, "DISABLE")
    for statement in BACK:
        connection.execute(sa.text(statement))
    for table, names in LISTS.items():
        save = sa.text(SAVE[table]).bindparams(*map(_json, names))
        for rows in _batches(connection, table):
            connection.execute(save, _old_lists(connection, table, rows))
    _updated_at_triggers(connection, "ENABLE")
