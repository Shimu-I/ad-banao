"""The table diagram and the migration list in docs/03-data-model.md come from the code (P3-12)."""

import importlib.util
import sys
from pathlib import Path

import pytest
from sqlalchemy import (
    BigInteger,
    Column,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    MetaData,
    Numeric,
    String,
    Table,
    UniqueConstraint,
    text,
)

pytestmark = pytest.mark.tc("LINT-DB-013")

ROOT = Path(__file__).resolve().parents[3]


def _load():
    spec = importlib.util.spec_from_file_location("erd", ROOT / "scripts" / "erd.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


erd = _load()

DOC = f"""# Tables
before
{erd.start_marker("erd")}
old diagram
{erd.end_marker("erd")}
between
{erd.start_marker("migrations")}
{erd.end_marker("migrations")}
after
"""


def _child(*columns, **options):
    """A diagram of one parent and one child with the given columns."""
    metadata = MetaData()
    Table("shops", metadata, Column("id", BigInteger, primary_key=True), Column("place", BigInteger, unique=True))
    Table("items", metadata, *columns, **options)
    return erd.diagram(metadata).splitlines()


def _links(lines):
    return [line.strip() for line in lines if "--" in line]


def test_a_required_link_has_one_parent_and_many_children():
    lines = _child(
        Column("id", BigInteger, primary_key=True),
        Column("shop_id", ForeignKey("shops.id", ondelete="CASCADE"), nullable=False),
    )

    assert _links(lines) == ['shops ||--o{ items : "shop_id (cascade)"']


def test_an_optional_link_may_have_no_parent():
    lines = _child(
        Column("id", BigInteger, primary_key=True), Column("shop_id", ForeignKey("shops.id", ondelete="SET NULL"))
    )

    assert _links(lines) == ['shops |o--o{ items : "shop_id (set null)"']


def test_a_link_without_a_delete_rule_says_no_action():
    lines = _child(Column("id", BigInteger, primary_key=True), Column("shop_id", ForeignKey("shops.id")))

    assert _links(lines) == ['shops |o--o{ items : "shop_id (no action)"']


@pytest.mark.parametrize(
    "columns",
    [
        [Column("shop_id", ForeignKey("shops.id", ondelete="CASCADE"), primary_key=True)],
        [Column("shop_id", ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, unique=True)],
        [Column("shop_id", ForeignKey("shops.id", ondelete="CASCADE"), nullable=False), UniqueConstraint("shop_id")],
        [Column("shop_id", ForeignKey("shops.id", ondelete="CASCADE"), nullable=False),
         Index("one", "shop_id", unique=True)],
    ],
    ids=["primary key", "unique column", "unique constraint", "unique index"],
)  # fmt: skip
def test_a_unique_link_has_at_most_one_child(columns):
    assert _links(_child(*columns)) == ['shops ||--o| items : "shop_id (cascade)"']


@pytest.mark.parametrize("dialect", ["postgresql_where", "sqlite_where"])
def test_an_index_over_some_rows_does_not_make_a_link_unique(dialect):
    lines = _child(
        Column("shop_id", ForeignKey("shops.id", ondelete="CASCADE"), nullable=False),
        Column("is_first", BigInteger),
        Index("one", "shop_id", unique=True, **{dialect: text("is_first = 1")}),
    )

    assert _links(lines) == ['shops ||--o{ items : "shop_id (cascade)"']


def test_a_link_over_two_columns_is_one_line():
    lines = _child(
        Column("place", BigInteger, nullable=False),
        Column("shop_id", BigInteger),
        ForeignKeyConstraint(["place", "shop_id"], ["shops.place", "shops.id"], ondelete="RESTRICT"),
    )

    assert _links(lines) == ['shops |o--o{ items : "place, shop_id (restrict)"']


def test_columns_show_type_keys_and_whether_they_may_be_empty():
    lines = _child(
        Column("shop_id", ForeignKey("shops.id"), primary_key=True),
        Column("code", String(20), unique=True, nullable=False),
        Column("price", Numeric(12, 2)),
    )

    block = lines[lines.index("    items {") + 1 :]
    assert [line.strip() for line in block[: block.index("    }")]] == [
        "bigint shop_id PK, FK",
        "varchar(20) code UK",
        'numeric(12-2) price "may be empty"',
    ]


def test_the_diagram_does_not_depend_on_the_order_of_the_models():
    def build(names):
        metadata = MetaData()
        for name in names:
            Table(name, metadata, Column("id", BigInteger, primary_key=True))
        return erd.diagram(metadata)

    assert build(["b", "a"]) == build(["a", "b"])


def test_every_table_and_link_of_the_app_is_in_the_diagram():
    from app.db import models

    tables = models.Base.metadata.tables.values()
    lines = erd.diagram(models.Base.metadata).splitlines()

    assert {line.split()[0] for line in lines if line.endswith("{")} == {table.name for table in tables}
    assert len(_links(lines)) == sum(len(table.foreign_key_constraints) for table in tables)


def test_the_migration_list_has_every_revision_in_order():
    rows = [line for line in erd.migrations().splitlines() if line.startswith("| `")]

    numbers = [row.split("`")[1] for row in rows]
    files = sorted(path.name[:4] for path in (ROOT / "backend" / "alembic" / "versions").glob("[0-9]*.py"))
    assert numbers == files
    assert rows[0] == (
        "| `0001` | Initial schema: users, sessions, brands, products, ads, verification reports and checks |"
    )


def test_only_the_text_between_the_markers_changes():
    changed = erd.fill(DOC, {"erd": "new", "migrations": "list"})

    assert "old diagram" not in changed
    assert changed.startswith("# Tables\nbefore\n")
    assert "\nbetween\n" in changed
    assert changed.endswith("\nafter\n")
    assert erd.fill(changed, {"erd": "new", "migrations": "list"}) == changed


@pytest.mark.parametrize(
    "text",
    [
        DOC.replace(erd.end_marker("erd"), ""),
        DOC.replace(erd.start_marker("erd"), ""),
        DOC + erd.start_marker("erd"),
        f"{erd.end_marker('erd')}\n{erd.start_marker('erd')}\n",
    ],
    ids=["no end", "no start", "two starts", "end first"],
)
def test_missing_or_doubled_markers_are_refused(text):
    with pytest.raises(ValueError, match="erd"):
        erd.fill(text, {"erd": "new"})


@pytest.mark.tc("LINT-DOC-024")
def test_check_reports_a_stale_document_and_leaves_it_alone(tmp_path, capsys):
    document = tmp_path / "model.md"
    document.write_text(DOC, encoding="utf-8")

    assert erd.main(["--check", "--file", str(document)]) == 1
    assert document.read_text(encoding="utf-8") == DOC
    output = capsys.readouterr().out
    assert "-old diagram" in output
    assert "make erd" in output

    assert erd.main(["--file", str(document)]) == 0
    assert erd.main(["--check", "--file", str(document)]) == 0


@pytest.mark.tc("LINT-DOC-024")
def test_the_data_model_document_is_up_to_date(capsys):
    assert erd.main(["--check"]) == 0, capsys.readouterr().out


@pytest.mark.parametrize("stage", ["fast", "full"])
def test_ci_checks_the_document(stage):
    spec = importlib.util.spec_from_file_location("verify_for_erd", ROOT / "scripts" / "verify.py")
    verify = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = verify  # dataclasses look their module up here
    spec.loader.exec_module(verify)

    commands = [step.command[1:] for step in verify.stage_steps(stage, verify.Context(root=ROOT, web=ROOT / "web"))]
    assert ["scripts/erd.py", "--check"] in commands
