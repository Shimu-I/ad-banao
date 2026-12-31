"""How a price is written.

The web app writes the post text and the editor's price with the same rules (web/src/shared/lib/money.ts).
"""

from decimal import Decimal

from app.domain.catalog import Currency, Language

CURRENCY_MARKS: dict[str, str] = {
    Currency.BDT: "৳",
    Currency.USD: "$",
    Currency.EUR: "€",
    Currency.GBP: "£",
    Currency.INR: "₹",
}
_TO_BANGLA = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def format_price(amount: Decimal, currency: str, locale: str) -> str:
    """Write an amount with its currency mark first, for example ৳1,299, or ৳১,২৯৯ in Bangla.

    Args:
        amount: The amount; decimals are shown only when there are any.
        currency: A currency code. One without a mark is written out, as in "JPY 5".
        locale: The language of the text around the price ("en" or "bn").
    """
    text = f"{amount:,.2f}".removesuffix(".00")
    if locale == Language.BN:
        text = text.translate(_TO_BANGLA)
    mark = CURRENCY_MARKS.get(currency)
    return f"{mark}{text}" if mark else f"{currency} {text}"
