"""Triggers that give a brand, product or ad its workspace when the INSERT does not name one (ADR 0026).

The code before P3-03 knows only the owner of a brand, and it still serves while a new version starts. A brand goes to
the workspace its owner opened (made now when there is none), a product to its brand's and an ad to its product's.
The app itself always names the workspace.

SQLite cannot change a row before it is stored, so there the column starts as 0 and is corrected in the same statement.
Rebuilding one of these tables on SQLite (`batch_alter_table`) fails or loses the triggers: drop them first and create
them again afterwards.

TODO(P3-11): remove these together with brands.user_id.
"""

from sqlalchemy import BigInteger, MetaData, Table
from sqlalchemy.engine import Connection
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.compiler import SQLCompiler
from sqlalchemy.sql.functions import FunctionElement

TABLES = ("brands", "products", "ads")


class WorkspaceFromTrigger(FunctionElement[int]):
    """Column default of `workspace_id`: a value the triggers recognise as "not given"."""

    type = BigInteger()
    inherit_cache = True


@compiles(WorkspaceFromTrigger)
def _not_given(element: WorkspaceFromTrigger, compiler: SQLCompiler, **kwargs: object) -> str:
    return "NULL"


@compiles(WorkspaceFromTrigger, "sqlite")
def _not_given_sqlite(element: WorkspaceFromTrigger, compiler: SQLCompiler, **kwargs: object) -> str:
    return "0"


_POSTGRESQL_BRANDS = """
CREATE OR REPLACE FUNCTION set_brands_workspace() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.workspace_id IS NOT NULL THEN
        RETURN NEW;
    END IF;
    PERFORM 1 FROM users WHERE id = NEW.user_id FOR NO KEY UPDATE;
    NEW.workspace_id = (SELECT min(workspace_id) FROM workspace_members WHERE user_id = NEW.user_id AND role = 'owner');
    IF NEW.workspace_id IS NULL THEN
        INSERT INTO workspaces (name, slug, phone, default_locale, created_by)
        SELECT coalesce(nullif(business_name, ''), display_name),
            left(replace(gen_random_uuid()::text, '-', ''), 12), phone, language, id
        FROM users WHERE id = NEW.user_id RETURNING id INTO NEW.workspace_id;
        IF NEW.workspace_id IS NOT NULL THEN
            INSERT INTO workspace_members (workspace_id, user_id, role)
            VALUES (NEW.workspace_id, NEW.user_id, 'owner');
        END IF;
    END IF;
    RETURN NEW;
END
$$
"""

_SQLITE_BRANDS = """
CREATE TRIGGER trg_brands_set_workspace AFTER INSERT ON brands WHEN NEW.workspace_id = 0
BEGIN
    INSERT INTO workspaces (name, slug, phone, default_locale, created_by)
    SELECT coalesce(nullif(business_name, ''), display_name), lower(hex(randomblob(6))), phone, language, id
    FROM users WHERE id = NEW.user_id
    AND NOT EXISTS (SELECT 1 FROM workspace_members WHERE user_id = NEW.user_id AND role = 'owner');
    INSERT INTO workspace_members (workspace_id, user_id, role)
    SELECT id, NEW.user_id, 'owner' FROM workspaces WHERE created_by = NEW.user_id
    AND NOT EXISTS (SELECT 1 FROM workspace_members WHERE user_id = NEW.user_id AND role = 'owner')
    ORDER BY id DESC LIMIT 1;
    UPDATE brands SET workspace_id =
        (SELECT min(workspace_id) FROM workspace_members WHERE user_id = NEW.user_id AND role = 'owner')
    WHERE id = NEW.id;
END
"""


_POSTGRESQL_CHILDREN = (
    """
CREATE OR REPLACE FUNCTION set_products_workspace() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.workspace_id IS NULL THEN
        NEW.workspace_id = (SELECT workspace_id FROM brands WHERE id = NEW.brand_id);
    END IF;
    RETURN NEW;
END
$$
""",
    """
CREATE OR REPLACE FUNCTION set_ads_workspace() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.workspace_id IS NULL THEN
        NEW.workspace_id = (SELECT workspace_id FROM products WHERE id = NEW.product_id);
    END IF;
    RETURN NEW;
END
$$
""",
)

_SQLITE_CHILDREN = (
    """
CREATE TRIGGER trg_products_set_workspace AFTER INSERT ON products WHEN NEW.workspace_id = 0
BEGIN
    UPDATE products SET workspace_id = (SELECT workspace_id FROM brands WHERE id = NEW.brand_id) WHERE id = NEW.id;
END
""",
    """
CREATE TRIGGER trg_ads_set_workspace AFTER INSERT ON ads WHEN NEW.workspace_id = 0
BEGIN
    UPDATE ads SET workspace_id = (SELECT workspace_id FROM products WHERE id = NEW.product_id) WHERE id = NEW.id;
END
""",
)


def create_workspace_triggers(connection: Connection) -> None:
    """Create the trigger of each of the three tables."""
    if connection.dialect.name == "sqlite":
        for statement in (_SQLITE_BRANDS, *_SQLITE_CHILDREN):
            connection.exec_driver_sql(statement)
        return
    for statement in (_POSTGRESQL_BRANDS, *_POSTGRESQL_CHILDREN):
        connection.exec_driver_sql(statement)
    for table in TABLES:
        connection.exec_driver_sql(
            f"CREATE TRIGGER trg_{table}_set_workspace BEFORE INSERT ON {table} "
            f"FOR EACH ROW EXECUTE FUNCTION set_{table}_workspace()"
        )


def drop_workspace_triggers(connection: Connection) -> None:
    """Remove the triggers and, on PostgreSQL, their functions."""
    sqlite = connection.dialect.name == "sqlite"
    for table in TABLES:
        name = f"trg_{table}_set_workspace"
        connection.exec_driver_sql(f"DROP TRIGGER {name}" if sqlite else f"DROP TRIGGER {name} ON {table}")
        if not sqlite:
            connection.exec_driver_sql(f"DROP FUNCTION set_{table}_workspace()")


def add_workspace_triggers(target: MetaData, connection: Connection, tables: list[Table], **options: object) -> None:
    """After `create_all`: give the tables it just made the triggers the migrations would have made."""
    if set(TABLES) <= {table.name for table in tables}:
        create_workspace_triggers(connection)
