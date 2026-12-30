"""Values the catalogue tables are built with: limits, the colour rule and the currencies (P3-04, ADR 0027)."""

from sqlalchemy import MetaData, Table, insert, select
from sqlalchemy.engine import Connection

CLAIM_LENGTH = 300
"""Longest claim or feature. The forms allow less for a feature; a restored backup may hold up to this much."""

SPEC_NAME_LENGTH = 100

HEX_COLOR = "length(hex) = 7 AND substr(hex, 1, 1) = '#' AND ltrim(substr(hex, 2), '0123456789abcdef') = ''"
"""The CHECK '^#[0-9a-f]{6}$' in words both databases know: SQLite has no regular expressions."""

WHATSAPP_LENGTH = 16

WHATSAPP_NUMBER = (
    "length(whatsapp) BETWEEN 9 AND 16 AND substr(whatsapp, 1, 1) = '+' AND substr(whatsapp, 2, 1) <> '0' "
    "AND ltrim(substr(whatsapp, 2), '0123456789') = ''"
)
"""The CHECK for a number in the form E.164, such as +8801711223344; an empty column passes."""

CURRENCIES = (("BDT", "৳", 2), ("USD", "$", 2), ("EUR", "€", 2), ("GBP", "£", 2), ("INR", "₹", 2))
"""Code, symbol and decimals of each currency. A new one also needs a migration that adds its row."""


def add_currencies(target: MetaData, connection: Connection, tables: list[Table], **options: object) -> None:
    """After `create_all`: fill the table it just made with the rows the migrations would have added."""
    for table in tables:
        if table.name == "currencies" and connection.scalar(select(table.c.code).limit(1)) is None:
            rows = [{"code": code, "symbol": symbol, "minor_units": units} for code, symbol, units in CURRENCIES]
            connection.execute(insert(table), rows)


def kept_claims(old: list[str], new: list[str]) -> list[int]:
    """Positions in `old` of the claims that can stay when the list becomes `new`.

    Claims are listed by id, so those that stay must come first in the new list and in their old order; everything
    after them is added again.
    """
    kept: list[int] = []
    for text in new:
        start = kept[-1] + 1 if kept else 0
        if text not in old[start:]:
            break
        kept.append(old.index(text, start))
    return kept
