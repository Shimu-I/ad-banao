"""Price, percent, discount and unit parsing: the UT-NORM cases exactly as docs/testing/unit.md writes them."""

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.domain.normalize import (
    PercentParseError,
    PriceParseError,
    UnitParseError,
    check_discount,
    parse_percent,
    parse_price,
    parse_unit,
    units_equal,
)

D = Decimal


@pytest.mark.tc("UT-NORM-001")
def test_a_plain_number_is_an_exact_price_without_currency():
    parsed = parse_price("1299")

    assert parsed.amount == D("1299.00")
    assert parsed.currency is None
    assert parsed.qualifier is None
    assert parsed.is_exact


@pytest.mark.tc("UT-NORM-002")
def test_thousands_separator_and_taka_sign():
    parsed = parse_price("৳1,299")

    assert (parsed.amount, parsed.currency) == (D("1299.00"), "BDT")


@pytest.mark.tc("UT-NORM-003")
@pytest.mark.parametrize("text", ["BDT ১২৯৯", "১,২৯৯ টাকা"])
def test_code_prefix_and_bangla_digits(text):
    parsed = parse_price(text)

    assert (parsed.amount, parsed.currency) == (D("1299.00"), "BDT")


@pytest.mark.tc("UT-NORM-004")
def test_a_decimal_comma_is_ambiguous_and_the_error_shows_the_fix():
    with pytest.raises(PriceParseError) as error:
        parse_price("12,99")

    assert "ambiguous" in str(error.value)
    assert "12.99" in str(error.value)


@pytest.mark.tc("UT-NORM-005")
@pytest.mark.parametrize("value", ["12.999", D("1.005")])
def test_more_than_two_decimals_is_refused(value):
    with pytest.raises(PriceParseError, match="more than 2 decimal places"):
        parse_price(value)


@pytest.mark.tc("UT-NORM-006")
def test_two_currencies_are_refused():
    with pytest.raises(PriceParseError, match="more than one currency"):
        parse_price("$12 / ৳1400")


@pytest.mark.tc("UT-NORM-007")
@pytest.mark.parametrize(("text", "qualifier"), [("From ৳999", "from"), ("up to $50", "up_to")])
def test_qualifiers_make_a_price_not_exact(text, qualifier):
    parsed = parse_price(text)

    assert parsed.qualifier == qualifier
    assert not parsed.is_exact


@pytest.mark.tc("UT-NORM-008")
def test_each_invalid_type_or_value_has_its_own_message():
    messages = []
    for value in (None, True, "", "abc", float("nan"), float("inf")):
        with pytest.raises(PriceParseError) as error:
            parse_price(value)
        messages.append(str(error.value))

    assert len(set(messages)) == len(messages), messages


@pytest.mark.tc("UT-NORM-009")
def test_float_noise_is_removed():
    assert parse_price(19.99).amount == D("19.99")


@pytest.mark.tc("UT-NORM-010")
@pytest.mark.parametrize(
    ("value", "percent", "qualifier"),
    [
        ("50% off", "50", None),
        ("up to 50% off", "50", "up_to"),
        ("৫০%", "50", None),
        (12.5, "12.5", None),
        ("12.5 percent", "12.5", None),
    ],
)
def test_percent_forms(value, percent, qualifier):
    parsed = parse_percent(value)

    assert (parsed.value, parsed.qualifier) == (D(percent), qualifier)


@pytest.mark.tc("UT-NORM-011")
@pytest.mark.parametrize(
    ("value", "reason"),
    [
        (-1, "between 0 and 100"),
        (101, "between 0 and 100"),
        ("120%", "between 0 and 100"),
        ("10% and 20%", "more than one"),
    ],
)
def test_percent_bounds(value, reason):
    with pytest.raises(PercentParseError, match=reason):
        parse_percent(value)


@pytest.mark.tc("UT-NORM-012")
def test_discount_consistency_within_one_point():
    plain = check_discount(D("1500"), D("1000"))
    close = check_discount(D("1500"), D("1000"), D("33"))
    wrong = check_discount(D("1500"), D("1000"), D("35"))

    assert plain.consistent
    assert plain.actual_percent == D("33.33")
    assert close.consistent
    assert not wrong.consistent
    assert "33.33" in wrong.reason


@pytest.mark.tc("UT-NORM-013")
@pytest.mark.parametrize(
    ("original", "price", "reason"),
    [("0", "0", "greater than zero"), ("1000", "1200", "higher than the original")],
)
def test_invalid_discounts(original, price, reason):
    result = check_discount(D(original), D(price))

    assert not result.consistent
    assert reason in result.reason


@pytest.mark.tc("UT-NORM-014")
@pytest.mark.parametrize(
    ("first", "second", "equal"), [("500g", "0.5 kg", True), ("1L", "1000 ml", True), ("500g", "500ml", False)]
)
def test_units_equal(first, second, equal):
    assert units_equal(first, second) is equal


@pytest.mark.tc("UT-NORM-015")
def test_an_unparseable_unit_raises():
    with pytest.raises(UnitParseError):
        parse_unit("a handful")


@pytest.mark.tc("UT-NORM-016")
@given(
    amount=st.decimals(min_value=0, max_value=10**9, places=2, allow_nan=False, allow_infinity=False),
    taka_sign=st.booleans(),
)
def test_a_formatted_price_parses_back_to_the_same_amount(amount, taka_sign):
    text = ("৳" if taka_sign else "") + f"{amount:,.2f}"

    assert parse_price(text).amount == amount
