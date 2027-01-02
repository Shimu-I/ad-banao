"""Bangla on an ad (UT-RND-005): letters joined into the right shapes, the taka sign, and words that read back.

The pictures are compared with approved goldens on every computer, and Tesseract reads the words back in the font the
ads use. Hind Siliguri has goldens only: Tesseract misreads some of its conjuncts although they are drawn correctly.
"""

import io
import unicodedata

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.rendering.fonts import BANGLA_FONT, FONTS, TextFont, text_font
from app.rendering.render import _fit, render_ad, shapes_complex_text
from app.rendering.scene import AdScene
from tests.support.goldens import assert_matches_golden
from tests.support.ocr import READABLE, likeness, needs_tesseract

CONJUNCTS = {
    "khudha": "ক্ষুধা",
    "shri": "শ্রী",
    "oil": "বিশুদ্ধ সরিষার তেল",
    "health": "স্বাস্থ্যকর রান্না",
    "flower": "কৃষ্ণচূড়ার উজ্জ্বল রঙ",
}
BANGLA_FONTS = [key for key, font in FONTS.items() if "bn" in font.languages]


def _picture(text: str, font: TextFont) -> Image.Image:
    margin = 20
    size = round(font.getlength(text)) + 2 * margin, round(font.size * 1.5) + 2 * margin
    picture = Image.new("RGB", size, "white")
    font.draw(ImageDraw.Draw(picture), (margin, margin + font.size), text, "black")
    return picture


@pytest.mark.tc("UT-RND-005")
def test_raqm_is_active():
    assert shapes_complex_text()


@pytest.mark.tc("UT-RND-005")
@pytest.mark.parametrize("bangla", BANGLA_FONTS)
@pytest.mark.parametrize("name", list(CONJUNCTS))
def test_conjuncts_match_their_golden(name, bangla):
    assert_matches_golden(f"{bangla}-{name}", _picture(CONJUNCTS[name], text_font(80, 400, bangla)))


@pytest.mark.tc("UT-RND-005")
@pytest.mark.parametrize("bangla", BANGLA_FONTS)
@pytest.mark.parametrize("text", ["ক্ষুধা", "শ্রী"])
def test_a_conjunct_is_one_shape_and_not_letters_in_a_row(text, bangla):
    font = text_font(80, 400, bangla)
    letter_by_letter = sum(font.getlength(letter) for letter in text if unicodedata.category(letter) == "Lo")

    assert font.getlength(text) < letter_by_letter


@pytest.mark.tc("UT-RND-005")
def test_a_bangla_ad_matches_its_golden():
    scene = AdScene(
        headline="খাঁটি সরিষার তেল",
        tagline="বগুড়ার ঘানিতে ভাঙা, Cold pressed, একই সপ্তাহে বোতলজাত।",
        cta="এখনই কিনুন",
        price="৳১,২৯৯",
        original_price="৳১,৪৯৯",
        unit="১ লিটার",
        brand_name="Shonar Gram",
        size="ig",
        template="cream",
    )

    assert_matches_golden("bangla-ad", Image.open(io.BytesIO(render_ad(scene))))


@pytest.mark.tc("UT-RND-005")
@pytest.mark.parametrize("weight", [400, 500, 700])
@pytest.mark.parametrize("bangla", BANGLA_FONTS)
def test_the_taka_sign_is_drawn_as_a_sign(bangla, weight):
    font = text_font(80, weight, bangla)
    missing = ImageFont.truetype(str(FONTS["dm-sans"].files[400]), 80).getmask("৳").getbbox()

    [(part, used)] = font.runs("৳")

    assert part == "৳"
    assert used.getname()[0] == FONTS[bangla].family
    assert used.getmask("৳").getbbox() != missing


@pytest.mark.tc("UT-RND-005")
def test_each_part_of_a_text_uses_the_font_that_has_its_letters():
    parts = [(part, used.getname()[0]) for part, used in text_font(40, 400).runs("Oil খাঁটি তেল, ৳285!")]

    assert parts == [
        ("Oil ", "DM Sans"),
        ("খাঁটি তেল, ৳", "Noto Sans Bengali"),
        ("285!", "DM Sans"),
    ]


@pytest.mark.tc("UT-RND-005", "UT-RND-001")
def test_a_long_bangla_text_is_not_cut_inside_a_letter():
    word = "স্বাস্থ্যকর"
    shown = set()
    for width in range(60, 240, 5):
        _, lines, _ = _fit(f"{word} {word}", 40, 700, width, 30, 1.3)  # two lines where one fits
        shown.add(lines[0].removesuffix("..."))

    assert len(shown) > 3
    for part in (part for part in shown if part and len(part) < len(word)):
        assert word.startswith(part)
        assert not part.endswith("\u09cd")  # a joining sign with nothing to join
        assert unicodedata.category(word[len(part)])[0] != "M"  # a vowel sign was not taken from its letter


@needs_tesseract
@pytest.mark.tc("UT-RND-005")
@pytest.mark.parametrize("name", list(CONJUNCTS))
def test_tesseract_reads_the_words_back(name):
    assert likeness(_picture(CONJUNCTS[name], text_font(48, 400)), CONJUNCTS[name]) >= READABLE


@needs_tesseract
@pytest.mark.tc("UT-RND-005")
@pytest.mark.parametrize("name", ["oil", "health", "flower"])
def test_words_drawn_without_shaping_are_not_read_back(name):
    """The read-back is worth something: it fails for what a computer without Raqm would draw."""
    unshaped = ImageFont.truetype(str(FONTS[BANGLA_FONT].files[400]), 48, layout_engine=ImageFont.Layout.BASIC)

    assert likeness(_picture(CONJUNCTS[name], TextFont(48, unshaped, unshaped, 400)), CONJUNCTS[name]) < READABLE
