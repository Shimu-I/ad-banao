"""List every picture that a person, brand, product or ad names, and link them (P3-05, ADR 0028).

Works in batches and skips what is listed already, so it can run again. It reads no picture: the hash comes from the
name, the size from stored_files when the bytes are kept there. Width and height stay empty.

Revision ID: 0040
Revises: 0039
"""

import logging
import re
from collections.abc import Callable, Iterator, Sequence
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql, sqlite

from alembic import op

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None

BATCH = 1000
KIND_OF_COLUMN = {
    "avatar_path": "avatar",
    "logo_path": "logo",
    "image_path": "product_photo",
    "rendered_image_path": "ad_render",
}
MIME = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
HASHED = re.compile(r".*/([0-9a-f]{64})\.[a-z]+")
FILES = sa.table(
    "files",
    *map(sa.column, ("workspace_id", "kind", "storage_key", "mime_type", "sha256", "byte_size", "created_by")),
    sa.column("created_at", sa.DateTime(timezone=True)),
)
STORED = sa.table(
    "stored_files", sa.column("key"), sa.column("size_bytes"), sa.column("created_at", sa.DateTime(timezone=True))
)
MOMENT = {"created_at": sa.DateTime(timezone=True)}

# Fixed statements by table, so that no name is ever put into SQL.
USERS = "SELECT id, avatar_path, created_at FROM users WHERE id > :last ORDER BY id LIMIT :size"
BRANDS = """SELECT id, workspace_id, user_id, logo_path, created_at FROM brands WHERE id > :last
    ORDER BY id LIMIT :size"""
PRODUCTS = """SELECT p.id, p.workspace_id, b.user_id, p.image_path, p.created_at
    FROM products p JOIN brands b ON b.id = p.brand_id WHERE p.id > :last ORDER BY p.id LIMIT :size"""
ADS = """SELECT a.id, a.workspace_id, b.user_id, a.rendered_image_path, a.scene, a.created_at
    FROM ads a JOIN products p ON p.id = a.product_id JOIN brands b ON b.id = p.brand_id
    WHERE a.id > :last ORDER BY a.id LIMIT :size"""

LINKS = {
    "users": """UPDATE users SET avatar_file_id = (SELECT f.id FROM files f WHERE f.workspace_id IS NULL
            AND f.created_by = users.id AND f.storage_key = users.avatar_path)
        WHERE avatar_file_id IS NULL AND avatar_path IS NOT NULL AND id BETWEEN :first AND :last""",
    "brands": """UPDATE brands SET logo_file_id = (SELECT f.id FROM files f WHERE f.workspace_id = brands.workspace_id
            AND f.storage_key = brands.logo_path)
        WHERE logo_file_id IS NULL AND logo_path IS NOT NULL AND id BETWEEN :first AND :last""",
    "products": """INSERT INTO product_images (product_id, position, workspace_id, file_id, is_primary)
        SELECT p.id, 0, p.workspace_id, f.id, true FROM products p
        JOIN files f ON f.workspace_id = p.workspace_id AND f.storage_key = p.image_path
        WHERE p.id BETWEEN :first AND :last
        AND NOT EXISTS (SELECT 1 FROM product_images i WHERE i.product_id = p.id)""",
}
BACK = {
    "users": """UPDATE users SET avatar_path = (SELECT f.storage_key FROM files f WHERE f.id = users.avatar_file_id)
        WHERE id BETWEEN :first AND :last""",
    "brands": """UPDATE brands SET logo_path = (SELECT f.storage_key FROM files f WHERE f.id = brands.logo_file_id)
        WHERE id BETWEEN :first AND :last""",
    "products": """UPDATE products SET image_path = (SELECT f.storage_key FROM files f
            JOIN product_images i ON i.file_id = f.id WHERE i.product_id = products.id AND i.is_primary),
        image_sha256 = (SELECT f.sha256 FROM files f
            JOIN product_images i ON i.file_id = f.id WHERE i.product_id = products.id AND i.is_primary)
        WHERE id BETWEEN :first AND :last""",
}

log = logging.getLogger("alembic.runtime.migration")


def _updated_at_triggers(connection: sa.Connection, state: str) -> None:
    """Naming the same picture in another way is not a change of the row, so updated_at must stay."""
    if connection.dialect.name == "postgresql":
        for table in LINKS:
            op.execute(f"ALTER TABLE {table} {state} TRIGGER trg_{table}_set_updated_at")


def _batches(connection: sa.Connection, query: str) -> Iterator[Sequence[sa.Row[Any]]]:
    types = MOMENT | ({"scene": sa.JSON()} if query is ADS else {})
    last = 0
    while rows := connection.execute(sa.text(query).columns(**types), {"last": last, "size": BATCH}).all():
        yield rows
        last = rows[-1].id


def _scene_pictures(scene: object) -> list[tuple[object, str]]:
    """What an ad was drawn from; these may be older pictures than its product and brand have now."""
    if not isinstance(scene, dict):
        return []
    named = [(scene.get("photo_key"), "product_photo"), (scene.get("logo_key"), "logo")]
    background = scene.get("background")
    if isinstance(background, str) and background.startswith("ai:"):
        named.append((background.removeprefix("ai:"), "background"))
    return named


def _pictures(row: sa.Row[Any]) -> list[tuple[str, str]]:
    """Key and kind of every picture one row names."""
    named = [(getattr(row, column, None), kind) for column, kind in KIND_OF_COLUMN.items()]
    named += _scene_pictures(getattr(row, "scene", None))
    return [(key, kind) for key, kind in named if key and isinstance(key, str)]


def _file(row: sa.Row[Any], key: str, kind: str) -> dict[str, Any]:
    person = getattr(row, "user_id", row.id)  # a row of users is the person
    return {
        "workspace_id": getattr(row, "workspace_id", None),
        "kind": kind,
        "storage_key": key,
        "mime_type": MIME.get(key.rpartition(".")[2], "application/octet-stream"),
        "sha256": match[1] if (match := HASHED.fullmatch(key)) else None,
        "byte_size": None,
        "created_by": person,
        "created_at": row.created_at,
    }


def _add(connection: sa.Connection, files: list[dict[str, Any]]) -> None:
    if not files:
        return
    keys = {file["storage_key"] for file in files}
    stored = {row.key: row for row in connection.execute(sa.select(STORED).where(STORED.c.key.in_(keys)))}
    for file in files:
        if file["storage_key"] in stored:
            row = stored[file["storage_key"]]
            file["byte_size"], file["created_at"] = row.size_bytes, row.created_at
    dialect = postgresql if connection.dialect.name == "postgresql" else sqlite
    connection.execute(dialect.insert(FILES).on_conflict_do_nothing(), files)


def _each_batch(connection: sa.Connection, query: str, name: str, work: Callable[[dict[str, int]], object]) -> None:
    for rows in _batches(connection, query):
        _add(connection, [_file(row, *picture) for row in rows for picture in _pictures(row)])
        work({"first": rows[0].id, "last": rows[-1].id})
        log.info("files: %s %s to %s done", name, rows[0].id, rows[-1].id)


def upgrade() -> None:
    """Fill files, then the links to it."""
    connection = op.get_bind()
    _updated_at_triggers(connection, "DISABLE")
    for name, query in (("users", USERS), ("brands", BRANDS), ("products", PRODUCTS)):
        link = sa.text(LINKS[name])
        _each_batch(connection, query, name, lambda limits, link=link: connection.execute(link, limits))
    _each_batch(connection, ADS, "ads", lambda limits: None)
    _updated_at_triggers(connection, "ENABLE")


def downgrade() -> None:
    """Write today's keys into the old columns, for the code that reads them."""
    connection = op.get_bind()
    _updated_at_triggers(connection, "DISABLE")
    for name, query in (("users", USERS), ("brands", BRANDS), ("products", PRODUCTS)):
        for rows in _batches(connection, query):
            connection.execute(sa.text(BACK[name]), {"first": rows[0].id, "last": rows[-1].id})
    _updated_at_triggers(connection, "ENABLE")
