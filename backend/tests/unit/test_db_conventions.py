"""Schema conventions of P3-01: public ids, and constraint names, id types and JSON types in the model metadata."""

import re
from datetime import timedelta

import pytest
from sqlalchemy import JSON, CheckConstraint, Table
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import DeclarativeBase, Mapped

from app.db import models  # noqa: F401  (registers the tables)
from app.db.conventions import ArchiveMixin, PrimaryKey
from app.db.session import Base
from app.domain.ids import uuid7

TABLES = Base.metadata.sorted_tables
PG = postgresql.dialect()
NAME_PATTERNS = {
    "PrimaryKeyConstraint": r"pk_{table}",
    "ForeignKeyConstraint": r"fk_{table}_\w+",
    "UniqueConstraint": r"uq_{table}_\w+",
    "CheckConstraint": r"ck_{table}_(?!ck_)\w+",
}


@pytest.mark.tc("IT-DB-003")
def test_a_public_id_is_a_version_7_uuid_that_starts_with_the_time(clock):
    first = uuid7()
    clock.shift(timedelta(milliseconds=1))
    second = uuid7()

    assert first.version == 7
    assert first.variant == "specified in RFC 4122"
    assert first.int >> 80 == 1_767_225_600_000  # 2026-01-01T00:00Z in milliseconds
    assert first < second


@pytest.mark.tc("IT-DB-003")
def test_public_ids_made_in_the_same_millisecond_differ(clock):
    assert len({uuid7() for _ in range(1000)}) == 1000


@pytest.mark.tc("LINT-DB-013")
@pytest.mark.parametrize("table", TABLES, ids=lambda table: table.name)
def test_constraints_and_indexes_follow_the_naming_convention(table: Table):
    for constraint in table.constraints:
        pattern = NAME_PATTERNS[type(constraint).__name__].format(table=table.name)
        name = PG.identifier_preparer.format_constraint(constraint)
        assert re.fullmatch(pattern, name or ""), f"{name} does not match {pattern}"
    for index in table.indexes:
        assert index.name.startswith(f"ix_{table.name}_")


@pytest.mark.tc("LINT-DB-013")
@pytest.mark.parametrize("table", TABLES, ids=lambda table: table.name)
def test_ids_are_64_bit_and_json_is_jsonb_on_postgresql(table: Table):
    # A currency (P3-04) and a check rule (P3-08) are known by their code; every other link is a row number.
    codes = {"currencies.code", "check_rules.code"}
    links = [c for c in table.columns if any(k.target_fullname not in codes for k in c.foreign_keys)]
    ids = [c for c in table.columns if c.name == "id"] + links
    assert {c.type.compile(PG) for c in ids} <= {"BIGINT"}
    assert {c.type.compile(sqlite.dialect()) for c in ids} <= {"INTEGER"}  # SQLite numbers only INTEGER keys itself
    documents = [c for c in table.columns if isinstance(c.type, JSON)]
    assert {c.type.compile(PG) for c in documents} <= {"JSONB"}


@pytest.mark.tc("LINT-DB-013")
@pytest.mark.parametrize("name", ["users", "brands", "products", "ads"])
def test_the_main_tables_have_a_public_id_and_timestamps_with_defaults(name):
    table = Base.metadata.tables[name]

    assert not table.c.public_id.nullable
    assert any(index.unique and list(index.columns) == [table.c.public_id] for index in table.indexes)
    assert table.c.created_at.server_default is not None
    assert table.c.updated_at.server_default is not None


@pytest.mark.tc("LINT-DB-013")
def test_the_archive_mixin_adds_an_empty_archived_at():
    class Other(DeclarativeBase):
        pass

    class Thing(ArchiveMixin, Other):
        __tablename__ = "things"
        id: Mapped[PrimaryKey]

    column = Thing.__table__.c.archived_at
    assert column.nullable
    assert column.type.timezone
    assert Thing().archived_at is None
    assert not [c for c in Thing.__table__.constraints if isinstance(c, CheckConstraint)]
