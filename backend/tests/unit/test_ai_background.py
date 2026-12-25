"""AI backgrounds: the prompt, the daily allowance, and the Cloudflare call with the network replaced."""

import base64

import httpx
import pytest

from app.core.config import Settings
from app.domain import ai_background
from app.domain.ai_background import AiBackgroundError
from app.providers import backgrounds

SETTINGS = Settings(_env_file=None, cloudflare_account_id="acc", cloudflare_api_token="token")
PICTURE = base64.b64encode(b"picture").decode()


@pytest.fixture(autouse=True)
def _nothing_used(monkeypatch):
    monkeypatch.setattr(ai_background, "_used", {})


@pytest.fixture
def answer(monkeypatch):
    """Makes the picture service give this response (or raise this error); returns the requests it got."""

    def _answer(reply):
        sent = []

        def post(url, **request):
            sent.append((url, request))
            if isinstance(reply, Exception):
                raise reply
            return reply

        monkeypatch.setattr(httpx, "post", post)
        return sent

    return _answer


@pytest.mark.tc("API-QUOTA-001")
def test_the_allowance_is_per_person_and_a_failed_try_is_given_back():
    ai_background.take_turn(1, 2)
    ai_background.take_turn(1, 2)
    with pytest.raises(AiBackgroundError, match="You have made 2 AI backgrounds today"):
        ai_background.take_turn(1, 2)
    ai_background.take_turn(2, 2)

    ai_background.give_back(1)
    ai_background.give_back(3)  # never took a turn

    ai_background.take_turn(1, 2)
    assert sorted(ai_background._used.values()) == [1, 2]


@pytest.mark.tc("API-QUOTA-001")
def test_yesterdays_turns_are_forgotten():
    ai_background._used[1, "2000-01-01"] = 5

    ai_background.take_turn(1, 1)

    assert list(ai_background._used.values()) == [1]


@pytest.mark.tc("API-QUOTA-001")
def test_the_prompt_asks_for_no_text_and_only_hints_at_the_product():
    prompt = ai_background.build_prompt("luxury", "Oil <b>50%</b> " + "x" * 80)

    assert prompt.startswith(ai_background.MOODS["luxury"][1])
    assert "no text, no letters, no logos, no people, no products" in prompt
    assert "<" not in prompt
    assert "x" * 50 not in prompt
    assert "Mood suited" not in ai_background.build_prompt("luxury", "!!!")
    with pytest.raises(AiBackgroundError, match="listed moods"):
        ai_background.build_prompt("nope")


@pytest.mark.tc("API-QUOTA-001")
def test_it_is_available_only_with_both_keys():
    assert backgrounds.available(SETTINGS)
    assert not backgrounds.available(Settings(_env_file=None, cloudflare_account_id="acc", cloudflare_api_token=""))


@pytest.mark.tc("SEC-SSRF-001")
@pytest.mark.parametrize("body", [{"result": {"image": PICTURE}}, {"image": PICTURE}])
def test_the_picture_is_asked_from_cloudflare_and_decoded(answer, body):
    sent = answer(httpx.Response(200, json=body))

    assert backgrounds.generate(SETTINGS, "a scene") == b"picture"

    [(url, request)] = sent
    assert url == "https://api.cloudflare.com/client/v4/accounts/acc/ai/run/@cf/black-forest-labs/flux-1-schnell"
    assert request["headers"] == {"Authorization": "Bearer token"}
    assert request["json"]["prompt"] == "a scene"


@pytest.mark.tc("API-QUOTA-001")
@pytest.mark.parametrize(
    ("reply", "message"),
    [
        (httpx.ConnectError("no"), "did not answer"),
        (httpx.Response(401), "refused the key"),
        (httpx.Response(403), "refused the key"),
        (httpx.Response(429), "used up"),
        (httpx.Response(400, text="Daily LIMIT reached"), "used up"),
        (httpx.Response(500), "error 500"),
        (httpx.Response(200, text="<html>"), "something unexpected"),
        (httpx.Response(200, json=["x"]), "something unexpected"),
        (httpx.Response(200, json={"result": None}), "something unexpected"),
    ],
)
def test_each_failure_has_words_for_the_person(answer, reply, message):
    answer(reply)

    with pytest.raises(AiBackgroundError, match=message):
        backgrounds.generate(SETTINGS, "a scene")
