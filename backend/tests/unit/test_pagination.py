"""Cursors and page cutting of app/domain/pagination.py (P2-14); catalogue rows are proposed in the pull request."""

import pytest

from app.domain.pagination import cut_page, decode_cursor, encode_cursor


@pytest.mark.tc("API-AD-009")
@pytest.mark.parametrize("row_id", [1, 10, 2_147_483_647])
def test_a_cursor_leads_back_to_its_row(row_id):
    cursor = encode_cursor(row_id)

    assert decode_cursor(cursor) == row_id
    assert str(row_id) not in cursor  # opaque: clients must not build or read one


@pytest.mark.tc("API-AD-009")
@pytest.mark.parametrize("cursor", ["", "7", "!!!!", "MDc", "LTU", "MA", "é", "Nw==", "A" * 500, "YWJj"])
def test_anything_the_api_did_not_make_is_refused(cursor):
    with pytest.raises(ValueError, match="cursor"):
        decode_cursor(cursor)


@pytest.mark.tc("API-AD-009")
@pytest.mark.parametrize(
    ("rows", "shown", "more"),
    [([], [], None), ([1, 2], [1, 2], None), ([1, 2, 3], [1, 2, 3], None), ([1, 2, 3, 4], [1, 2, 3], encode_cursor(3))],
)
def test_the_extra_row_only_says_that_there_is_more(rows, shown, more):
    assert cut_page(rows, 3, lambda row: row) == (shown, more)
