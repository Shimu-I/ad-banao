"""CSV export: UT-CSV-001 from docs/testing/unit.md and the unit half of SEC-INJ-003."""

import pytest

from app.domain.csv_export import csv_safe


@pytest.mark.tc("UT-CSV-001", "SEC-INJ-003")
@pytest.mark.parametrize("value", ["=1+1", "+x", "-x", "@x", "\tx", "\rx"])
def test_a_cell_that_could_run_as_a_formula_gets_a_quote(value):
    assert csv_safe(value) == "'" + value


@pytest.mark.tc("UT-CSV-001")
def test_a_plain_cell_is_unchanged():
    assert csv_safe("ok") == "ok"
