"""The bad-language list and the photo verdict reader."""

import pytest

from app.domain.moderation import bad_words_message, find_bad_words
from app.providers import vision


@pytest.mark.tc("UT-MOD-001")
def test_plain_rude_words_are_found():
    assert find_bad_words("This is shit quality") == ["shit"]
    assert find_bad_words("Damn good price!") == ["Damn"]


@pytest.mark.tc("UT-MOD-001")
def test_simple_disguises_are_found():
    for text in ("f*ck", "sh1t", "fuuuuck", "$hit", "bullsh*t", "shit!"):
        assert find_bad_words(text), text


@pytest.mark.tc("UT-MOD-001")
def test_banglish_and_bangla_script_are_found():
    assert find_bad_words("tumi magi") == ["magi"]
    assert find_bad_words("এটা হারামি জিনিস") == ["হারামি"]
    assert find_bad_words("চুদে ফেলব")


@pytest.mark.tc("UT-MOD-001")
def test_normal_ad_words_are_not_flagged():
    for text in (
        "Fresh mustard oil, class A",
        "Scunthorpe assassin",
        "Classic glass bottle",
        "Sale! Best price!",
        "Rice * 5 kg",
        "Great deal!!",
        "Cold pressed, no added colour",
        "ভালো মানের সরিষার তেল",
    ):
        assert find_bad_words(text) == [], text


@pytest.mark.tc("UT-MOD-001")
def test_nothing_to_check_is_fine():
    assert find_bad_words(None, "", "   ") == []


@pytest.mark.tc("UT-MOD-002")
def test_message_names_the_words():
    assert "“shit”" in bad_words_message(["shit"], "ad text")


@pytest.mark.tc("UT-MOD-003")
def test_photo_verdict_reads_the_models_json():
    assert (
        vision.parse_verdict('{"adult": false, "violent_or_disturbing": false, "hateful_symbols": false}') == vision.OK
    )
    assert vision.parse_verdict('{"adult": true, "violent_or_disturbing": false}') == vision.BLOCKED
    assert vision.parse_verdict('```json\n{"adult": false, "violent_or_disturbing": true}\n```') == vision.BLOCKED


@pytest.mark.tc("UT-MOD-004")
def test_an_unreadable_verdict_is_never_a_pass():
    assert vision.parse_verdict("sure, looks fine") == vision.FAILED
    assert vision.parse_verdict('{"adult": false}') == vision.FAILED


@pytest.mark.tc("UT-MOD-005")
def test_no_gemini_key_means_the_check_is_off():
    class NoKey:
        gemini_api_key = ""

    assert vision.judge_photo(NoKey(), b"anything") == vision.OFF
