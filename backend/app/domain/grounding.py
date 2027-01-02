"""Facts about a product and checks that generated text sticks to them.

Pure logic with no web or database imports, so it can be tested anywhere.
The rule: text written by an AI may only mention numbers, prices and claims
that the user entered. Anything else is reported, never silently accepted.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from app.domain.catalog import Currency
from app.domain.moderation import find_bad_words
from app.domain.normalize import _BANGLA_DIGITS, NormalizationError, parse_unit
from app.domain.phrases import has_phrase
from app.domain.records import BrandRecord, ProductRecord
from app.domain.sentences import Said, say

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_URL = re.compile(r"(?:https?://|www\.)\S+|\b[\w.-]+@[\w-]+(?:\.[\w-]+)*\.\w+\b", re.I)
_BARE_LINK = re.compile(r"(?<![\w@./-])(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/\S*)?", re.I)  # shop.example.com, without www.
# For hiding links. "today.Buy" has a dot too, so only endings that shops use count.
_USUAL_LINK = re.compile(r"\b[\w-]+(?:\.[\w-]+)*\.(?:(?:com|net|org|shop|store|co|bd)\b(?:/\S*)?|me/\S*)", re.I)
_PHONE = re.compile(r"(?<!\d)\+?\d[\d\s-]{8,}\d(?!\d)")
# How a phone number starts. Other runs of digits, such as "100 200 300 400", are the user's numbers.
_PHONE_START = re.compile(r"\+|0\d{2}|880[\s-]?1|\d{10}")
_BANGLADESH_PREFIX = re.compile(r"(?:00)?880(?=1\d{9}$)")
_CURRENCY_MARKS = {
    Currency.BDT: ("৳", "bdt", "tk", "taka"),
    Currency.USD: ("$", "usd"),
    Currency.EUR: ("€", "eur"),
    Currency.GBP: ("£", "gbp"),
    Currency.INR: ("₹", "inr"),
}

HIDDEN = "[contact]"

# Phrases that need support from the user's own text. Matched case-insensitively.
RISKY_PHRASES = (
    r"\bbest\b",
    r"#\s?1\b",
    r"\bno\.?\s?1\b",
    r"\bnumber\s+one\b",
    r"\bcheapest\b",
    r"\blowest\s+price\b",
    r"\bguarantee[sd]?\b",
    r"\b100\s?%",
    r"\bcures?\b",
    r"\bheals?\b",
    # A treat to eat, and "treat yourself", are no promise to heal.
    r"(?<!\ba )(?<!\bsweet )(?<!\btasty )(?<!\bspecial )(?<!\bfestive )(?<!\bdelicious )"
    r"\btreats?\b(?!\s+(?:yourself|your\s+(?:family|friends|guests|loved\s+ones))\b)",
    r"\bclinically\b",
    r"\bdoctor[- ]recommended\b",
    r"\bfda\b",
    r"\bcertified\b",
    r"\bbest[- ]sell(?:er|ing)\b",
    r"\bworld[- ]class\b",
    r"\bunmatched\b",
    r"\bno\s+side\s+effects\b",
    r"\bfree\s+(?:delivery|shipping)\b",
    r"\bwarranty\b",
    r"\blimited\s+time\b",
    r"\bwhile\s+stocks?\s+last\b",
)
_RISKY = tuple(re.compile(p, re.I) for p in RISKY_PHRASES)
BANGLA_CLAIMS = (
    "সেরা",
    "এক নম্বর",
    "সবচেয়ে সস্তা",
    "সবচেয়ে কম দাম",
    "গ্যারান্টি",
    "শতভাগ",
    "১০০%",
    "রোগ সারায়",
    "ডাক্তারের পরামর্শে",
    "পার্শ্বপ্রতিক্রিয়া নেই",
    "ফ্রি ডেলিভারি",
    "ওয়ারেন্টি",
    "সীমিত সময়",
    "স্টক সীমিত",
)
"""The same in Bangla, also with an ending. A test keeps them equal to `banned_claims` in the playbook."""


@dataclass(frozen=True)
class GroundingIssue:
    """One place where generated text strays from the facts: what kind, the text found and why."""

    code: str  # invented_number, wrong_currency, risky_claim, invented_contact, inappropriate_language
    field: str  # which generated field: description, headline, tagline, cta
    message: Said
    found: str


@dataclass(frozen=True)
class Facts:
    """The product and brand facts that generated text may use."""

    name: str
    price: Decimal | None
    original_price: Decimal | None
    currency: str
    unit: str | None
    key_features: tuple[str, ...] = ()
    allowed_claims: tuple[str, ...] = ()
    specs: dict[str, Any] = field(default_factory=dict)
    brand_name: str = ""
    tone_notes: str = ""
    contacts: tuple[str, ...] = ()
    """Phone numbers, links, page names and email addresses the user entered for the ad."""
    delivery_area: str = ""
    offer: str = ""
    """The offer of a brief and its last day, in the user's words."""

    @property
    def discount_percent(self) -> Decimal | None:
        """The discount in percent from the original price, or None when there is no discount."""
        if self.price is None or self.original_price is None or self.original_price <= self.price:
            return None
        return ((self.original_price - self.price) / self.original_price * 100).quantize(Decimal("1"))

    def source_text(self) -> str:
        """Everything the user typed, one entry per line. Claims, numbers and contacts must appear here."""
        parts = [self.name, self.unit or "", self.brand_name, *self.key_features, *self.allowed_claims, *self.contacts]
        parts += [self.delivery_area, self.offer]
        parts += [f"{k} {v}" for k, v in self.specs.items()]
        return "\n".join(p for p in parts if p)


def facts_from_product(product: ProductRecord, brand: BrandRecord | None = None) -> Facts:
    """Build Facts from a Product row (or any object with the same attributes)."""
    return Facts(
        name=(product.name or "").strip(),
        price=product.price,
        original_price=product.original_price,
        currency=product.currency or Currency.BDT,
        unit=product.unit,
        key_features=tuple(getattr(product, "key_features", None) or ()),
        allowed_claims=tuple(product.allowed_claims or ()),
        specs=dict(product.specs or {}),
        brand_name=(getattr(brand, "name", "") or "").strip(),
        tone_notes=(getattr(brand, "tone_notes", "") or "").strip(),
        contacts=tuple(c for c in (getattr(brand, "whatsapp", None), getattr(brand, "page_name", None)) if c),
        delivery_area=getattr(brand, "delivery_area", None) or "",
    )


def offer_facts(text: str, ends_on: date | None) -> str:
    """The offer of a brief as `Facts.offer`: the seller's words and the last day."""
    ends = f" until {ends_on.isoformat()}" if ends_on else ""
    return f"{text}{ends}".strip()


def hide_contacts(text: str) -> str:
    """The text with every phone number, link and email address replaced, for text that goes to an AI provider."""
    for pattern in (_URL, _USUAL_LINK):
        text = pattern.sub(HIDDEN, text)
    for phone in _entered_phones(text.translate(_BANGLA_DIGITS)):
        start = text.translate(_BANGLA_DIGITS).index(phone)
        text = text[:start] + HIDDEN + text[start + len(phone) :]
    return text


def _norm(number: Decimal) -> Decimal:
    return number.normalize() if number != 0 else Decimal(0)


def numbers_in(text: str) -> set[Decimal]:
    """Every number in the text as a Decimal, so 1,299 and 1299.00 are the same."""
    found: set[Decimal] = set()
    for match in _NUMBER.findall((text or "").translate(_BANGLA_DIGITS)):
        raw = match.rstrip(",")
        try:
            found.add(_norm(Decimal(raw.replace(",", ""))))
        except InvalidOperation:
            continue
    return found


def _entered_phones(source: str) -> list[str]:
    """The phone numbers in the user's text, as they were typed."""
    found = (match.group(0) for line in source.splitlines() for match in _PHONE.finditer(line))
    return [phone for phone in found if _PHONE_START.match(phone)]


def _phone_pattern(phone: str) -> re.Pattern[str]:
    """Match a phone number however its digits are grouped; one of Bangladesh also with or without the country code."""
    digits = re.sub(r"\D", "", phone)
    national = _BANGLADESH_PREFIX.sub("0", digits)
    if re.fullmatch(r"01\d{9}", national):
        start, digits = r"(?:(?:\+|00)?88[\s-]*)?0[\s-]*", national[1:]
    else:
        start = r"\+?"
    grouped = r"[\s-]*".join(digits)
    return re.compile(rf"(?<![\d+]){start}{grouped}(?!\d)")


def _link_key(link: str) -> str:
    """The same text for every way to write a link or an email address. Capitals count only in the path."""
    bare = re.sub(r"^(?:https?://)?(?:www\.)?", "", link, flags=re.I).rstrip(".,;:!?)।/")
    host, slash, path = bare.partition("/")
    return host.lower() + slash + path


def _cut(pattern: re.Pattern[str], text: str) -> str:
    """Cut out what the pattern finds, whether the digits are Bangla or not; the rest keeps its own digits."""
    kept, position = [], 0
    for match in pattern.finditer(text.translate(_BANGLA_DIGITS)):
        kept.append(text[position : match.start()])
        position = match.end()
    return " | ".join([*kept, text[position:]])


def _without_entered_contacts(text: str, source: str) -> str:
    """The text with the user's own contacts cut out, so that what is left can be checked for invented ones."""
    links = {_link_key(match.group(0)) for pattern in (_URL, _BARE_LINK) for match in pattern.finditer(source)}
    # The mark keeps the numbers before and after a contact from being read as one.
    rest = _URL.sub(lambda match: " | " if _link_key(match.group(0)) in links else match.group(0), text)
    for phone in _entered_phones(source.translate(_BANGLA_DIGITS)):
        rest = _cut(_phone_pattern(phone), rest)
    return rest


def allowed_numbers(facts: Facts) -> set[Decimal]:
    """Return every number the text may mention: prices, discount, unit amounts and their conversions.

    The digits of a phone number are not among them: "01711-223344" does not allow a price of 1711.
    """
    source = facts.source_text().translate(_BANGLA_DIGITS)
    for phone in _entered_phones(source):
        source = source.replace(phone, " | ")
    allowed = numbers_in(source)
    for amount in (facts.price, facts.original_price, facts.discount_percent):
        if amount is not None:
            allowed.add(_norm(Decimal(amount)))
    if facts.unit:
        try:
            quantity = parse_unit(facts.unit).quantity
            allowed.add(_norm(quantity))
            if parse_unit(facts.unit).dimension in ("mass", "volume"):
                allowed.add(_norm(quantity / 1000))
        except NormalizationError:
            pass
    return allowed


def _only_fact_numbers(text: str, phone_like: re.Match[str], allowed: set[Decimal]) -> bool:
    """Whether a phone-like run of digits is just several of the facts' numbers in a row, such as "285 320 500"."""
    if phone_like.group(0).startswith("+"):
        return False
    numbers = [
        number.group(0)
        for number in _NUMBER.finditer(text.translate(_BANGLA_DIGITS))
        if number.start() < phone_like.end() and number.end() > phone_like.start()
    ]
    # A number written with a leading zero ("01711") is a phone number's part, never a price or an amount.
    return len(numbers) > 1 and all(not re.match(r"0\d", n) and numbers_in(n) <= allowed for n in numbers)


def wrong_currency_marks(text: str, currency: str) -> list[str]:
    """The marks of other currencies in the text, such as "$" when the price is in taka."""
    lowered = text.lower()
    wrong: list[str] = []
    for code, marks in _CURRENCY_MARKS.items():
        if code == currency:
            continue
        for mark in marks:
            if mark.isalpha():
                if re.search(rf"(?<![a-z]){re.escape(mark)}(?![a-z])", lowered):
                    wrong.append(mark)
            elif mark in text:
                wrong.append(mark)
    return wrong


def check_generated_text(texts: dict[str, str], facts: Facts) -> list[GroundingIssue]:
    """Compare each generated field to the facts. An empty list means nothing was found."""
    issues: list[GroundingIssue] = []
    allowed = allowed_numbers(facts)
    entered = facts.source_text()
    for fld, text in texts.items():
        if not text:
            continue
        unknown = _without_entered_contacts(text, entered)
        for number in sorted(numbers_in(unknown)):
            if number not in allowed:
                issues.append(
                    GroundingIssue(
                        "invented_number",
                        fld,
                        say("text.invented_number", field=fld, found=number),
                        f"{number:f}",
                    )
                )
        for mark in wrong_currency_marks(text, facts.currency):
            issues.append(
                GroundingIssue(
                    "wrong_currency",
                    fld,
                    say("text.wrong_currency", field=fld, found=mark, currency=facts.currency),
                    mark,
                )
            )
        rude = find_bad_words(text)
        if rude:
            issues.append(
                GroundingIssue(
                    "inappropriate_language", fld, say("text.inappropriate_language", field=fld, found=rude[0]), rude[0]
                )
            )
        for match in _URL.finditer(unknown):
            issues.append(
                GroundingIssue(
                    "invented_contact",
                    fld,
                    say("text.invented_contact", field=fld),
                    match.group(0),
                )
            )
        for match in _PHONE.finditer(unknown):
            if _only_fact_numbers(unknown, match, allowed):
                continue
            issues.append(
                GroundingIssue(
                    "invented_contact",
                    fld,
                    say("text.invented_phone", field=fld),
                    match.group(0),
                )
            )
        issues += _unsupported_claims(fld, text, entered)
    return issues


def _unsupported_claims(field_name: str, text: str, entered: str) -> list[GroundingIssue]:
    """The risky phrases in the text that the user did not enter, in both languages."""
    source = entered.lower()
    english = [match.group(0) for pattern in _RISKY for match in pattern.finditer(text)]
    found = [phrase for phrase in english if phrase.strip().lower() not in source]
    found += [claim for claim in BANGLA_CLAIMS if has_phrase(text, claim) and not has_phrase(entered, claim)]
    return [
        GroundingIssue("risky_claim", field_name, say("text.risky_claim", field=field_name, found=one), one)
        for one in found
    ]
