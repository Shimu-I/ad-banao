"""Constraint names follow the naming convention (P3-01, ADR 0024).

Databases made before this revision hold PostgreSQL's own names (users_pkey). Alembic applies the convention of the
models to the older revisions too, so a database made today already has most of the new names. This revision
therefore reads the names that are there. SQLite cannot rename a constraint and never looks one up by name.

Revision ID: 0016
Revises: 0015
"""

from collections.abc import Callable

import sqlalchemy as sa

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

EXPLICIT = {"fk_brands_user_id_users"}
"""Named in revision 0002, whose downgrade drops it by this name."""


def _conventional(kind: str, table: str, columns: str, referred: str) -> str:
    return {"pk": f"pk_{table}", "uq": f"uq_{table}_{columns}", "fk": f"fk_{table}_{columns}_{referred}"}[kind]


def _postgresql_default(kind: str, table: str, columns: str, referred: str) -> str:
    return {"pk": f"{table}_pkey", "uq": f"{table}_{columns}_key", "fk": f"{table}_{columns}_fkey"}[kind]


def _rename(name_for: Callable[[str, str, str, str], str]) -> None:
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return
    inspector = sa.inspect(connection)
    for table in sorted(set(inspector.get_table_names()) - {"alembic_version"}):
        primary_key = inspector.get_pk_constraint(table)
        wanted = {primary_key["name"]: name_for("pk", table, "", "")}
        for unique in inspector.get_unique_constraints(table):
            wanted[unique["name"]] = name_for("uq", table, "_".join(unique["column_names"]), "")
        for key in inspector.get_foreign_keys(table):
            columns = "_".join(key["constrained_columns"])
            wanted[key["name"]] = name_for("fk", table, columns, key["referred_table"])
        for check in inspector.get_check_constraints(table):
            # The convention adds the prefix a second time to the names written out in 0009 and 0014.
            wanted[check["name"]] = check["name"].replace(f"ck_{table}_ck_{table}_", f"ck_{table}_")
        for old, new in wanted.items():
            if old != new and old not in EXPLICIT:
                op.execute(f'ALTER TABLE "{table}" RENAME CONSTRAINT "{old}" TO "{new}"')


def upgrade() -> None:
    """Rename every constraint that does not have its conventional name yet."""
    _rename(_conventional)


def downgrade() -> None:
    """Go back to the names PostgreSQL gives by itself."""
    _rename(_postgresql_default)
