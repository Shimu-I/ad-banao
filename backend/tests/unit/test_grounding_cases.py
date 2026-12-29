"""Grounding of AI text in the user's facts: the UT-GRD cases with fixture F1 from docs/testing/unit.md."""

from dataclasses import replace
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.domain.grounding import Facts, allowed_numbers, check_generated_text, numbers_in
from app.domain.moderation import LATIN_WORDS, find_bad_words

D = Decimal
F1 = Facts(
    name="Mustard Oil",
    price=D("285"),
    original_price=D("320"),
    currency="BDT",
    unit="500ml",
    key_features=("cold pressed",),
    allowed_claims=(),
)


def issues(text: str, facts: Facts = F1, field: str = "headline"):
    return check_generated_text({field: text}, facts)


@pytest.mark.tc("UT-GRD-001")
def test_numbers_are_normalised():
    assert numbers_in("1,299 and 1299.00 and ১২৯৯") == {D("1299")}


@pytest.mark.tc("UT-GRD-002")
def test_allowed_numbers_include_the_discount_and_unit_conversions():
    assert allowed_numbers(F1) == {D("285"), D("320"), D("11"), D("500"), D("0.5")}


@pytest.mark.tc("UT-GRD-003")
def test_an_invented_number_is_flagged():
    found = issues("Now only ৳199")

    assert [(issue.code, issue.found) for issue in found] == [("invented_number", "199")]


@pytest.mark.tc("UT-GRD-004")
def test_a_wrong_currency_is_flagged():
    found = issues("Just $285", field="tagline")

    assert ("wrong_currency", "$") in [(issue.code, issue.found) for issue in found]


@pytest.mark.tc("UT-GRD-005")
def test_invented_contacts_are_flagged():
    texts = {"description": "Call 01711-123456", "cta": "www.x.com", "tagline": "a@b.com"}

    contacts = [issue for issue in check_generated_text(texts, F1) if issue.code == "invented_contact"]

    assert len(contacts) == 3


@pytest.mark.tc("UT-GRD-006")
def test_unsupported_risky_claims_are_flagged():
    found = issues("The best oil, 100% pure, guaranteed")

    assert {issue.found for issue in found if issue.code == "risky_claim"} == {"best", "100%", "guaranteed"}


@pytest.mark.tc("UT-GRD-007")
def test_a_claim_in_the_facts_is_supported():
    facts = replace(F1, allowed_claims=("100% pure",))

    assert not [issue for issue in issues("100% pure", facts) if "100" in issue.found]


@pytest.mark.tc("UT-GRD-008")
def test_rude_words_are_inappropriate_language():
    word = sorted(LATIN_WORDS)[0]

    assert "inappropriate_language" in [issue.code for issue in issues(f"Mustard oil {word}")]


@pytest.mark.tc("UT-GRD-009")
def test_clean_text_has_no_issues():
    assert issues("Cold pressed mustard oil, ৳285 for 500ml") == []


FACT_WORDS = ("Mustard", "Oil", "cold", "pressed", "Cold pressed", "for", "only", "and", "now")
FACT_NUMBERS = ("285", "285.00", "৳285", "২৮৫", "320", "৳320.00", "11%", "500ml", "500 ml", "0.5", "Tk 285", "BDT 320")


@pytest.mark.tc("UT-GRD-010")
@given(st.lists(st.sampled_from(FACT_WORDS + FACT_NUMBERS), max_size=12), st.sampled_from([" ", ", ", " - ", ". "]))
def test_text_made_of_the_facts_is_never_flagged(pieces, joiner):
    assert issues(joiner.join(pieces)) == []


@pytest.mark.tc("REG-030")
def test_fact_numbers_in_a_row_are_not_a_phone_number():
    assert issues("Mustard Oil 285 320 500") == []
    assert issues("২৮৫ ৩২০ ৫০০") == []


@pytest.mark.tc("REG-030", "UT-GRD-005")
@pytest.mark.parametrize("text", ["01711 123456", "0285 320 500", "+285 320 500 11", "285 320 5000", "285320500285"])
def test_a_phone_number_is_still_flagged(text):
    assert "invented_contact" in {issue.code for issue in issues(text)}


PHONE = "01711-223344"
SHOP = "shop.example.com"
IN_THE_BRAND = replace(F1, brand_name=f"Shonar Gram {PHONE} {SHOP}")
IN_THE_CONTACT = replace(F1, contacts=(PHONE, SHOP))


@pytest.mark.tc("UT-GRD-012")
@pytest.mark.parametrize("facts", [IN_THE_BRAND, IN_THE_CONTACT], ids=["brand", "contact"])
@pytest.mark.parametrize(
    "text",
    [
        "Call 01711-223344",
        "Call 01711223344 now",
        "Call +880 1711-223344",
        "Call +88 01711-223344",
        "Call 008801711223344",
        "কল করুন ০১৭১১-২২৩৩৪৪",
        "Call 01711-223344 500ml ৳285",  # numbers of the facts right behind the phone number
        "See shop.example.com",
        "See www.shop.example.com.",
        "অর্ডার: https://Shop.Example.com/।",
    ],
)
def test_a_contact_in_the_facts_may_be_repeated(facts, text):
    assert issues(text, facts) == []


@pytest.mark.tc("UT-GRD-012")
@pytest.mark.parametrize("facts", [IN_THE_BRAND, IN_THE_CONTACT], ids=["brand", "contact"])
@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Call 01811-556677", "01811-556677"),
        ("Call 01711-223344 or 01811-556677", "01811-556677"),
        ("Call 01711-2233445", "01711-2233445"),  # one digit more is another number
        ("See www.other.example.com", "www.other.example.com"),
        ("See www.shop.example.com.evil.example", "www.shop.example.com.evil.example"),
        ("See https://shop.example.com/sale", "https://shop.example.com/sale"),  # a page nobody entered
        ("Write to a@shop.example.com", "a@shop.example.com"),
    ],
)
def test_a_contact_that_is_not_in_the_facts_is_still_flagged(facts, text, found):
    contacts = [issue.found for issue in issues(text, facts) if issue.code == "invented_contact"]

    assert contacts == [found]


@pytest.mark.tc("UT-GRD-012")
def test_an_entered_number_with_another_country_code_is_refused():
    assert issues("Call +1 01711-223344", IN_THE_CONTACT) != []


@pytest.mark.tc("UT-GRD-012")
def test_other_forms_of_entered_contacts():
    facts = replace(F1, contacts=("+8801711223344", "+44 20 7946 0958", "https://www.fb.com/Shonar", "me@shop.co.bd"))

    assert issues("Call 01711-223344 or +442079460958", facts) == []
    assert issues("fb.com/Shonar, https://fb.com/Shonar, Me@Shop.co.bd", facts) == []
    assert [issue.found for issue in issues("me@shop.co.uk", facts)] == ["me@shop.co.uk"]
    assert [issue.found for issue in issues("www.fb.com/shonar", facts)] == ["www.fb.com/shonar"]


@pytest.mark.tc("UT-GRD-012", "UT-GRD-003")
def test_the_digits_of_a_phone_number_are_no_price():
    assert [(issue.code, issue.found) for issue in issues("Only ৳1711", IN_THE_CONTACT)] == [
        ("invented_number", "1711")
    ]


@pytest.mark.tc("UT-GRD-012", "REG-030")
def test_numbers_in_a_row_in_the_facts_stay_numbers():
    facts = replace(F1, key_features=("sizes 100 200 300 400",))

    assert issues("Sizes 100 and 400", facts) == []


@pytest.mark.tc("UT-MOD-001")
@pytest.mark.parametrize("word", sorted(LATIN_WORDS))
def test_every_listed_word_is_found_in_any_case(word):
    assert find_bad_words(f"good oil {word} here")
    assert find_bad_words(f"good oil {word.upper()} here")
