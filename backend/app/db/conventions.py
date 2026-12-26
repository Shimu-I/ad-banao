"""What every table shares: constraint names, id and JSON types, common columns and the updated_at trigger (ADR 0024).

Migrations import the trigger statements from here. Changing them therefore changes old revisions too: add a new
statement under a new name instead.
"""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any, cast

from sqlalchemy import JSON, BigInteger, Column, DateTime, Integer, MetaData, String, Table, Uuid, func
from sqlalchemy.dialects.postgresql import CITEXT, JSONB
from sqlalchemy.engine import Connection
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.compiler import SQLCompiler
from sqlalchemy.sql.functions import FunctionElement

from app.domain.ids import uuid7

NAMING_CONVENTION = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
}
"""Names of constraints and indexes. A CHECK is named in the model by its last part only (`name="status"`)."""

BIG_ID = BigInteger().with_variant(Integer(), "sqlite")
"""64-bit ids. SQLite numbers rows by itself only when the key is declared INTEGER, which is 64-bit there anyway."""

JSON_DOCUMENT = JSON().with_variant(JSONB(), "postgresql")
"""JSON, stored as JSONB on PostgreSQL. JSONB does not keep the order of an object's keys."""

NULLABLE_JSON_DOCUMENT = JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")
"""The same, but None is stored as SQL NULL instead of the JSON value null."""

EMAIL_LENGTH = 254

EMAIL_ADDRESS = (
    String(EMAIL_LENGTH)
    .with_variant(CITEXT(), "postgresql")
    .with_variant(String(EMAIL_LENGTH, collation="NOCASE"), "sqlite")
)
"""An email address: "A@x.co" and "a@x.co" are equal, so they cannot both be stored in a unique column."""

CREATE_CITEXT = "CREATE EXTENSION IF NOT EXISTS citext"

PrimaryKey = Annotated[int, mapped_column(BIG_ID, primary_key=True)]


def utcnow() -> datetime:
    """Return the current time in UTC."""
    return datetime.now(UTC)


class RandomUuid(FunctionElement[uuid.UUID]):
    """Column default for rows that are not written through the models (older code, SQL by hand): a random UUID."""

    type = Uuid()
    inherit_cache = True


@compiles(RandomUuid)
def _random_uuid(element: RandomUuid, compiler: SQLCompiler, **kwargs: object) -> str:
    return "gen_random_uuid()"


@compiles(RandomUuid, "sqlite")
def _random_uuid_sqlite(element: RandomUuid, compiler: SQLCompiler, **kwargs: object) -> str:
    return "(lower(hex(randomblob(16))))"


class PublicIdMixin:
    """A UUID that may be shown outside, in place of the row number."""

    public_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), default=uuid7, server_default=RandomUuid(), unique=True, index=True
    )


class TimestampMixin:
    """When the row was made and last changed.

    The app sets both, so the times it returns are the stored ones. The database fills them in for SQL written by hand:
    a default on insert, and on PostgreSQL the trigger below on update.
    """

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, server_default=func.now()
    )


class ArchiveMixin:
    """Archived instead of deleted (ADR 0006): empty while the row is in use."""

    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# An UPDATE that sets updated_at itself keeps its value: the app's answer and the stored row must not differ.
# clock_timestamp(), because now() is the start of the transaction and could be earlier than created_at.
CREATE_UPDATED_AT_FUNCTION = """
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
    IF NEW.updated_at IS NOT DISTINCT FROM OLD.updated_at THEN
        NEW.updated_at = clock_timestamp();
    END IF;
    RETURN NEW;
END
$$
"""
DROP_UPDATED_AT_FUNCTION = "DROP FUNCTION set_updated_at()"


def create_updated_at_trigger(table: str) -> str:
    """The statement that makes PostgreSQL advance `updated_at` on every UPDATE of a table (PostgreSQL only)."""
    return (
        f"CREATE TRIGGER trg_{table}_set_updated_at BEFORE UPDATE ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )


def drop_updated_at_trigger(table: str) -> str:
    """The statement that removes the trigger of a table again."""
    return f"DROP TRIGGER trg_{table}_set_updated_at ON {table}"


def add_citext(target: MetaData, connection: Connection, tables: list[Table], **options: object) -> None:
    """Before `create_all`: make sure PostgreSQL knows the type of email columns."""
    if tables and connection.dialect.name == "postgresql":
        connection.exec_driver_sql(CREATE_CITEXT)


def keep_unmapped(model: type[Any], *columns: Column[Any]) -> None:
    """Leave columns in a table that the model no longer reads or writes, until the contract step drops them (P3-11).

    Without them the models and the migrations would disagree.
    """
    table = cast("Table", model.__table__)
    for column in columns:
        table.append_column(column)


def add_updated_at_triggers(target: MetaData, connection: Connection, tables: list[Table], **options: object) -> None:
    """After `create_all`: give the tables it just made the triggers the migrations would have made."""
    names = [table.name for table in tables if "updated_at" in table.columns]
    if connection.dialect.name != "postgresql" or not names:
        return
    connection.exec_driver_sql(CREATE_UPDATED_AT_FUNCTION)
    for name in names:
        connection.exec_driver_sql(create_updated_at_trigger(name))
