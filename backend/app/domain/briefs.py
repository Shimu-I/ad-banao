"""What an ad should do and for whom, read from the seller's own words. Pure logic.

A draft only fills in a form: the person sees every value and saves it, or not. Choices (goal, buyers, festival) may be
understood from the words. Facts (prices, the words of an offer) must be in the text, whoever read it.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields
from decimal import Decimal
from enum import StrEnum
from typing import Any, TypeVar

from app.domain.catalog import AdSize, Currency, GoalId, Language, OccasionId, SegmentId
from app.domain.grounding import numbers_in, wrong_currency_marks
from app.domain.normalize import NormalizationError, parse_price, price_pair_problem

MAX_QUESTIONS = 2
OFFER_LENGTH = 200

Choice = TypeVar("Choice", bound=StrEnum)


class BriefField(StrEnum):
    """What a draft can fill in, and what can be asked."""

    PRODUCT = "product_id"
    GOAL = "goal"
    PRICE = "price"
    ORIGINAL_PRICE = "original_price"
    OFFER = "offer_text"
    SEGMENT = "segment"
    AUDIENCE = "audience_id"
    OCCASION = "occasion"
    LANGUAGE = "language"
    SIZE = "size"


@dataclass(frozen=True)
class BriefDraft:
    """The values found so far; None for what the words did not say. Its names are those of `BriefField`."""

    product_id: int | None = None
    goal: GoalId | None = None
    price: Decimal | None = None
    original_price: Decimal | None = None
    offer_text: str | None = None
    segment: SegmentId | None = None
    audience_id: int | None = None
    occasion: OccasionId | None = None
    language: Language | None = None
    size: AdSize | None = None

    def values(self) -> dict[str, Any]:
        """Every field by name."""
        return {field.name: getattr(self, field.name) for field in fields(self)}

    def filled(self) -> list[BriefField]:
        """The fields that have a value."""
        return [BriefField(name) for name, value in self.values().items() if value is not None]


# The first entry that fits wins, so the more special ones come first. A Bangla word also counts with an ending.
_GOALS = {
    GoalId.RESTOCK: ("back in stock", "restock", "restocked", "আবার স্টক", "আবার এসেছে", "স্টকে এসেছে"),
    GoalId.OFFER: ("offer", "offers", "sale", "discount", "অফার", "ছাড়", "ডিসকাউন্ট"),
    GoalId.LAUNCH: ("new", "launch", "launching", "just arrived", "নতুন"),
    GoalId.MESSAGES: ("inbox", "message us", "messages", "ইনবক্স", "মেসেজ"),
    GoalId.AWARENESS: ("follow", "followers", "page likes", "get known", "পরিচিতি", "ফলো"),
    GoalId.SELL_NOW: ("sell", "order", "orders", "buy", "বিক্রি", "অর্ডার", "কিনুন"),
}
_OCCASIONS = {
    OccasionId.EID: ("eid", "ঈদ"),
    OccasionId.POHELA_BOISHAKH: ("pohela boishakh", "boishakh", "boishakhi", "বৈশাখ"),
    OccasionId.VICTORY_DAY: ("victory day", "বিজয় দিবস"),
    OccasionId.WINTER: ("winter", "শীত"),
    OccasionId.WEDDING: ("wedding", "weddings", "বিয়ে"),
    OccasionId.BACK_TO_SCHOOL: ("back to school", "স্কুল খোলা", "স্কুল শুরু"),
}
_SEGMENTS = {
    SegmentId.EXPAT_BANGLADESHIS: ("abroad", "expat", "expats", "প্রবাসী"),
    SegmentId.TOWN_AND_RURAL: ("village", "villages", "rural", "গ্রামের", "মফস্বল"),
    SegmentId.FAMILY_SHOPPERS: ("family", "families", "parents", "mothers", "পরিবার", "মায়েদের"),
    SegmentId.URBAN_GEN_Z: ("students", "teenagers", "gen z", "young people", "তরুণ", "শিক্ষার্থী"),
    SegmentId.YOUNG_PROFESSIONALS: ("professionals", "office", "চাকরিজীবী", "অফিস"),
    SegmentId.PREMIUM_BUYERS: ("premium", "luxury", "প্রিমিয়াম"),
}
_LANGUAGES = {Language.BN: ("in bangla", "in bengali", "বাংলায়"), Language.EN: ("in english", "ইংরেজিতে")}
_SIZES = {
    AdSize.STORY: ("story", "stories", "reel", "reels", "স্টোরি", "রিল"),
    AdSize.BANNER: ("banner", "cover", "ব্যানার", "কভার"),
    AdSize.IG: ("instagram", "ইনস্টাগ্রাম"),
    AdSize.FB: ("facebook", "ফেসবুক"),
}
_BANGLA = re.compile(r"[\u0980-\u09e3]")  # letters and their signs; the taka sign and the digits say no language
_AMOUNT = r"\d(?:[\d,]*\d)?(?:\.\d+)?"  # \d also means Bangla digits
_PERCENT = r"(?:%|percent\b|ভাগ|শতাংশ)"
_PRICE = re.compile(
    rf"(?:৳|\b(?:tk|bdt|taka|price|was|now)\b\.?|দাম|মূল্য|[$€£₹])\s*:?\s*(?:৳|\btk\b\.?)?\s*({_AMOUNT})(?![\d,.]*\d)(?!\s*{_PERCENT})"
    rf"|({_AMOUNT})\s*(?:৳|/-|(?:tk|bdt|taka)\b|টাকা)",
    re.I,
)
_OFFER = re.compile(
    rf"\bbuy\s+\d+,?\s+get\s+\d+(?:\s+free)?\b|{_AMOUNT}\s*%\s*(?:off\b|discount\b|ছা(?:\u09dc|\u09a1\u09bc)|ডিসকাউন্ট)",
    re.I,
)


def _plain(text: str) -> str:
    """The text for comparing: one form for each letter, no capitals, single spaces."""
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def _says(text: str, phrase: str) -> bool:
    """Whether the plain text has the phrase as whole words. Bangla words take endings, so only their start counts."""
    wanted = _plain(phrase)
    end = "" if _BANGLA.search(wanted) else r"(?!\w)"
    return re.search(rf"(?<![\w\u0980-\u09ff]){re.escape(wanted)}{end}", text) is not None


def has_phrase(text: str, phrase: str) -> bool:
    """Whether the text has the phrase as whole words, in any case; a Bangla one also with an ending."""
    return _says(_plain(text), phrase)


def _first(text: str, choices: Mapping[Choice, tuple[str, ...]]) -> Choice | None:
    return next((choice for choice, phrases in choices.items() if any(_says(text, one) for one in phrases)), None)


def mentioned(text: str, names: Iterable[tuple[int, str]]) -> int | None:
    """The id of the longest name that the text contains, in any case; None when two names fit equally well."""
    plain = _plain(text)
    found = sorted(((len(_plain(name)), row_id) for row_id, name in names if _says(plain, name)), reverse=True)
    if not found or (len(found) > 1 and found[0][0] == found[1][0]):
        return None
    return found[0][1]


def basic_draft(text: str, currency: str = Currency.BDT) -> BriefDraft:
    """Read the words with plain rules, for when no AI can. It finds less than an AI, but nothing that is not there."""
    plain = _plain(text)
    amounts = [first or second for first, second in _PRICE.findall(text)]
    prices = sorted({price for amount in amounts if (price := _exact(amount)) is not None})
    offer = _OFFER.search(text)
    language = _first(plain, _LANGUAGES) or (Language.BN if _BANGLA.search(text) else None)
    return checked_draft(
        {
            "goal": GoalId.OFFER if offer else _first(plain, _GOALS),
            "segment": _first(plain, _SEGMENTS),
            "occasion": _first(plain, _OCCASIONS),
            "language": language,
            "size": _first(plain, _SIZES),
            "price": prices[0] if len(prices) in (1, 2) else None,
            "original_price": prices[1] if len(prices) == 2 else None,  # noqa: PLR2004  (now and before)
            "offer_text": offer.group(0) if offer else None,
        },
        text,
        currency,
    )


def checked_draft(reply: Mapping[str, Any], text: str, currency: str = Currency.BDT) -> BriefDraft:
    """The draft without the facts that the seller did not write.

    Args:
        reply: The choices, the prices and the words of the offer, by the names of `BriefDraft`.
        text: What the seller wrote.
        currency: The currency of the product. Prices in a text with another one are not taken.
    """
    price, original = _written(reply.get("price"), text), _written(reply.get("original_price"), text)
    if wrong_currency_marks(text, currency):
        price = original = None
    if original is not None and (price is None or price_pair_problem(price, original)):
        original = None
    segment, occasion = reply.get("segment"), reply.get("occasion")
    if segment == SegmentId.FESTIVE_SHOPPERS and occasion is None:
        segment = None
    offer = " ".join((reply.get("offer_text") or "").split())
    if len(offer) > OFFER_LENGTH or offer not in " ".join(text.split()):
        offer = ""
    return BriefDraft(
        goal=reply.get("goal"),
        price=price,
        original_price=original,
        offer_text=offer or None,
        segment=segment,
        occasion=occasion,
        language=reply.get("language"),
        size=reply.get("size"),
    )


def questions_for(draft: BriefDraft, *, product_has_price: bool, product_has_discount: bool) -> list[BriefField]:
    """What a brief still needs, the most important first; at most two things are asked."""
    has_offer = product_has_discount or draft.original_price is not None or draft.offer_text is not None
    missing = {
        BriefField.PRODUCT: draft.product_id is None,
        BriefField.GOAL: draft.goal is None,
        BriefField.PRICE: draft.price is None and not product_has_price,
        BriefField.OFFER: draft.goal == GoalId.OFFER and not has_offer,
    }
    return [field for field, is_missing in missing.items() if is_missing][:MAX_QUESTIONS]


def brief_problem(goal: str, segment: str | None, occasion: str | None, *, has_offer: bool) -> str | None:
    """Why no ad can be planned from these choices, or None."""
    if goal == GoalId.OFFER and not has_offer:
        return "Say what the offer is: give the product an old price, or describe the offer in words."
    if segment == SegmentId.FESTIVE_SHOPPERS and occasion is None:
        return "Festival shoppers need a festival: choose the occasion."
    return None


def _exact(value: object) -> Decimal | None:
    """The amount, when it is one exact price above zero."""
    if not isinstance(value, (str, int, float, Decimal)):
        return None
    try:
        parsed = parse_price(value)
    except NormalizationError:
        return None
    return parsed.amount if parsed.is_exact and parsed.amount > 0 else None


def _written(value: object, text: str) -> Decimal | None:
    """The amount, when this number is in the text."""
    amount = _exact(value)
    return amount if amount is not None and numbers_in(f"{amount:f}") <= numbers_in(text) else None
