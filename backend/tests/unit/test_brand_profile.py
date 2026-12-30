"""The brand profile without a database: contacts, font pairs, the colours of a logo (P5-06).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (UT-BRAND-001 to 005).
"""

import io
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw
from pydantic import ValidationError

from app.ai.playbook.loader import load_playbook
from app.domain.catalog import TypePairId
from app.domain.grounding import check_generated_text, facts_from_product
from app.domain.logo_colors import logo_colors
from app.domain.normalize import NormalizationError, parse_whatsapp
from app.schemas.profiles import BrandCreate, BrandUpdate

RED, GREEN, BLUE = "#c8102e", "#0b6e4f", "#1d3557"


def _picture(mode="RGB", size=(256, 256), ground="#ffffff", shapes=(), kind="PNG"):
    image = Image.new(mode, size, ground)
    draw = ImageDraw.Draw(image)
    for box, colour in shapes:
        draw.rectangle(box, fill=colour)
    out = io.BytesIO()
    image.save(out, kind)
    return out.getvalue()


# --- WhatsApp -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "typed",
    [
        "01711223344",
        "01711-223344",
        "+880 1711 223344",
        "8801711223344",
        "008801711223344",
        "+88001711223344",
        "০১৭১১-২২৩৩৪৪",
        " (01711) 223.344 ",
        "\u202a+880 1711-223344\u202c",  # copied from a phone's contact list
    ],
)
def test_every_way_to_write_a_mobile_number_gives_the_same_number(typed):
    assert parse_whatsapp(typed) == "+8801711223344"


@pytest.mark.parametrize(
    ("typed", "number"), [("+44 7911 123456", "+447911123456"), ("0091 98765 43210", "+919876543210")]
)
def test_a_number_of_another_country_needs_its_code(typed, number):
    assert parse_whatsapp(typed) == number


@pytest.mark.parametrize(
    "typed",
    [
        "1711223344",
        "0171122334",
        "01211223344",
        "+880171122334",
        "+88017112233445",
        "7911123456",
        "+0123456789",
        "+1234567890123456",
        "call me",
        "+",
        "",
    ],
)
def test_a_number_that_is_not_whole_is_refused(typed):
    with pytest.raises(NormalizationError, match="Write the whole WhatsApp number"):
        parse_whatsapp(typed)


# --- the form -------------------------------------------------------------------------------------------------------


def test_the_form_cleans_what_is_typed():
    brand = BrandCreate(
        name="Shonar",
        vision="  Pure food for every home ",
        style_text="  ",
        traits=["bold", "calm", "bold"],
        words_always=[" cold   pressed ", "Cold pressed", ""],
        whatsapp="01711-223344",
        page_name=" Shonar Gram ",
    )

    assert brand.vision == "Pure food for every home"
    assert brand.style_text is None
    assert brand.traits == ["bold", "calm"]
    assert brand.words_always == ["cold pressed"]
    assert (brand.whatsapp, brand.page_name, brand.delivery_area) == ("+8801711223344", "Shonar Gram", None)
    assert BrandUpdate(whatsapp=" ").model_dump(exclude_unset=True) == {"whatsapp": None}


@pytest.mark.parametrize(
    "fields",
    [
        {"vision": "x" * 301},
        {"style_text": "x" * 501},
        {"traits": ["bold", "calm", "modern", "friendly"]},
        {"traits": ["grumpy"]},
        {"traits": None},
        {"type_pair": "comic"},
        {"words_always": [f"word {number}" for number in range(21)]},
        {"words_never": ["x" * 101]},
        {"words_never": None},
        {"whatsapp": "12345"},
        {"page_name": "x" * 101},
        {"delivery_area": "x" * 201},
    ],
)
def test_the_form_refuses_what_does_not_fit(fields):
    with pytest.raises(ValidationError):
        BrandUpdate(**fields)


def test_the_font_pairs_are_those_of_the_playbook():
    assert [pair.id for pair in load_playbook().type_pairs] == list(TypePairId)


# --- contacts in the facts ------------------------------------------------------------------------------------------


def _facts(**brand):
    product = SimpleNamespace(
        name="Mug", price=None, original_price=None, currency="BDT", unit=None, specs={}, allowed_claims=[]
    )
    return facts_from_product(product, SimpleNamespace(name="Acme", tone_notes="", **brand))


def test_words_may_repeat_the_contacts_of_the_brand():
    facts = _facts(whatsapp="+8801711223344", page_name="fb.com/acme24", delivery_area="Free delivery in Dhaka 1207")
    texts = {"tagline": "WhatsApp 01711-223344, www.fb.com/acme24", "cta": "Free delivery in Dhaka 1207"}

    assert check_generated_text(texts, facts) == []


def test_other_contacts_and_promises_are_still_refused():
    facts = _facts(whatsapp="+8801711223344", page_name=None, delivery_area=None)
    texts = {"tagline": "Call 01811-223344", "cta": "Free delivery"}

    assert {issue.code for issue in check_generated_text(texts, facts)} >= {"invented_contact", "risky_claim"}


# --- the colours of a logo ------------------------------------------------------------------------------------------


def test_the_colours_come_with_the_most_common_first():
    logo = _picture(shapes=[((20, 20, 160, 160), RED), ((170, 170, 230, 230), BLUE)])

    first, second = logo_colors(logo), logo_colors(logo)

    assert first == ["#ffffff", RED, BLUE]
    assert second == first


def test_a_clear_ground_is_no_colour():
    assert logo_colors(_picture("RGBA", ground=(0, 0, 0, 0), shapes=[((20, 20, 160, 160), GREEN)])) == [GREEN]
    assert logo_colors(_picture("RGBA", ground=(0, 0, 0, 0))) == []


def test_there_are_at_most_five_and_no_two_look_alike():
    stripes = ["#000000", "#ffffff", "#d00000", "#00a000", "#0000d0", "#f0d000", "#a000a0", "#00c0c0"]
    many = _picture(shapes=[((32 * place, 0, 32 * place + 31, 255), one) for place, one in enumerate(stripes)])
    nearly_one = _picture(ground="#c8102e", shapes=[((0, 0, 100, 255), "#c9122f")])

    assert len(logo_colors(many)) == 5
    assert set(logo_colors(many)) <= set(stripes)
    assert logo_colors(nearly_one) == ["#c8102e"]


def test_a_photo_like_logo_gives_a_few_colours_too():
    up = Image.linear_gradient("L")
    image = Image.merge("RGB", (up, up.rotate(90), up.rotate(180)))
    out = io.BytesIO()
    image.save(out, "JPEG")

    assert 1 <= len(logo_colors(out.getvalue())) <= 5


@pytest.mark.parametrize("mode", ["L", "P", "1", "I;16"])
def test_every_kind_of_accepted_picture_can_be_read(mode):
    image = Image.new("L", (128, 128), 0).convert("I;16" if mode == "I;16" else mode)
    out = io.BytesIO()
    image.save(out, "PNG")

    assert logo_colors(out.getvalue()) == ["#000000"]


def test_the_colours_of_a_cmyk_jpeg_are_read():
    assert len(logo_colors(_picture("CMYK", ground=(0, 200, 200, 0), kind="JPEG"))) == 1
