"""The Cloudflare and Gemini adapters and the photo check, with the HTTP call replaced. No network."""

import base64
import io
import json

import httpx
import pytest
from PIL import Image
from pydantic import ValidationError

from app.ai.router import AiTask
from app.ai.schemas import CopyReply
from app.ai.setup import router_from_settings
from app.core.config import AiSettings, Settings
from app.domain.generation import ProviderError, QuotaReachedError
from app.providers import llm, vision

CLOUDFLARE = {"cloudflare_account_id": "acc", "cloudflare_api_token": "token"}
BOTH = {"gemini_api_key": "g", **CLOUDFLARE}
CLEAN = {"adult": False, "violent_or_disturbing": False, "hateful_symbols": False}


@pytest.fixture
def web(monkeypatch):
    """Records each request and answers with the queued responses (status, body)."""

    class Web:
        def __init__(self):
            self.sent, self.answers = [], []

        def post(self, url, *, headers, json, timeout):
            self.sent.append((url, headers, json))
            status, body = self.answers.pop(0)
            return httpx.Response(status, json=body)

    fake = Web()
    monkeypatch.setattr(httpx, "post", fake.post)
    return fake


def settings(**values):
    return AiSettings(_env_file=None, **values)


def photo():
    out = io.BytesIO()
    Image.new("RGB", (900, 600), "red").save(out, "PNG")
    return out.getvalue()


def gemini_reply(verdict):
    return {"candidates": [{"content": {"parts": [{"text": json.dumps(verdict)}]}}]}


@pytest.mark.tc("UT-GEN-014")
def test_the_default_chains_and_models():
    ai = settings(gemini_api_key="g", groq_api_key="q", openrouter_api_key="o", **CLOUDFLARE)

    assert [(p.name, p.model) for p in llm.providers_from_settings(ai)] == [
        ("gemini", "gemini-3.5-flash-lite"),
        ("groq", "openai/gpt-oss-120b"),
        ("openrouter", "google/gemma-4-31b-it:free"),
        ("cloudflare", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"),
    ]
    assert [(p.name, p.model) for p in vision.photo_checkers(settings(**BOTH))] == [
        ("cloudflare", "@cf/meta/llama-3.2-11b-vision-instruct"),
        ("gemini", "gemini-3.5-flash-lite"),
    ]


@pytest.mark.tc("UT-GEN-014")
def test_the_order_comes_from_settings_and_a_wrong_name_is_refused():
    ai = settings(gemini_api_key="g", groq_api_key="q", copy_chain=" groq , gemini", vision_chain="")

    assert [p.name for p in llm.providers_from_settings(ai)] == ["groq", "gemini"]
    assert vision.photo_checkers(ai) == []
    with pytest.raises(ValidationError, match="groq"):
        settings(vision_chain="groq")


@pytest.mark.tc("UT-GEN-011")
def test_the_router_takes_its_budgets_from_settings(web):
    router = router_from_settings(Settings(_env_file=None, gemini_api_key="g", ai_gemini_daily_budget=0))
    writer = router.writers(AiTask.COPY, CopyReply)[0]

    with pytest.raises(ProviderError, match="limit of 0 calls"):
        writer.complete("prompt")
    assert web.sent == []


@pytest.mark.tc("UT-GEN-002")
@pytest.mark.parametrize("response", [{"a": 1}, '{"a": 1}'])
def test_cloudflare_text_is_asked_for_json_and_returned_as_text(web, response):
    web.answers = [(200, {"result": {"response": response}})]

    raw = llm.CloudflareProvider("acc", "token", "@cf/model").complete("write")

    url, headers, body = web.sent[0]
    assert json.loads(raw) == {"a": 1}
    assert url == "https://api.cloudflare.com/client/v4/accounts/acc/ai/run/@cf/model"
    assert headers == {"Authorization": "Bearer token"}
    assert body["messages"] == [{"role": "user", "content": "write"}]
    assert body["response_format"] == {"type": "json_object"}


@pytest.mark.tc("UT-GEN-006")
@pytest.mark.parametrize("body", [{}, {"result": None}, {"result": {"response": None}}, []])
def test_a_cloudflare_reply_without_text_is_a_provider_error(web, body):
    web.answers = [(200, body)]

    with pytest.raises(ProviderError, match="no text"):
        llm.CloudflareProvider("acc", "token", "@cf/model").complete("write")


@pytest.mark.tc("UT-GEN-012")
def test_only_status_429_is_a_quota_error(web):
    web.answers = [(429, {}), (500, {})]
    provider = llm.CloudflareProvider("acc", "token", "@cf/model")

    with pytest.raises(QuotaReachedError):
        provider.complete("write")
    with pytest.raises(ProviderError) as failed:
        provider.complete("write")
    assert not isinstance(failed.value, QuotaReachedError)


@pytest.mark.tc("UT-GEN-006")
def test_the_photo_check_asks_cloudflare_first_with_a_small_copy(web):
    web.answers = [(200, {"result": {"response": "Here you go: " + json.dumps(CLEAN)}})]

    assert vision.judge_photo(settings(**BOTH), photo()) == vision.OK

    [(url, _, body)] = web.sent
    assert url.endswith("/ai/run/@cf/meta/llama-3.2-11b-vision-instruct")
    prefix, encoded = body["image"].split(",")
    assert prefix == "data:image/jpeg;base64"
    with Image.open(io.BytesIO(base64.b64decode(encoded))) as sent:
        assert max(sent.size) == vision.MAX_SIDE


@pytest.mark.tc("UT-GEN-006")
def test_the_photo_check_goes_on_to_gemini_when_cloudflare_fails(web):
    web.answers = [(403, {}), (200, gemini_reply({**CLEAN, "adult": True}))]

    assert vision.judge_photo(settings(**BOTH), photo()) == vision.BLOCKED
    assert "generativelanguage.googleapis.com" in web.sent[1][0]


@pytest.mark.tc("UT-GEN-006")
@pytest.mark.parametrize(
    "answer",
    [{"promptFeedback": {"blockReason": "SAFETY"}}, {"candidates": [{"finishReason": "PROHIBITED_CONTENT"}]}],
)
def test_a_picture_gemini_refuses_to_look_at_is_blocked(web, answer):
    web.answers = [(200, answer)]

    assert vision.judge_photo(settings(gemini_api_key="g"), photo()) == vision.BLOCKED


@pytest.mark.tc("UT-GEN-013", "UT-GEN-006")
def test_an_unreadable_photo_verdict_is_repaired_once_then_reported_as_not_checked(web):
    vague = {"adult": "probably not", "violent_or_disturbing": False}
    web.answers = [(200, gemini_reply(vague)), (200, gemini_reply(vague))]

    assert vision.judge_photo(settings(gemini_api_key="g"), photo()) == vision.FAILED
    assert len(web.sent) == 2


@pytest.mark.tc("UT-GEN-006")
def test_a_file_that_is_no_picture_is_not_sent(web):
    assert vision.judge_photo(settings(gemini_api_key="g"), b"not a picture") == vision.FAILED
    assert web.sent == []


@pytest.mark.tc("UT-GEN-012")
def test_the_app_router_remembers_that_the_photo_check_is_out_of_quota(web):
    router = router_from_settings(settings(gemini_api_key="g"))
    web.answers = [(429, {})]

    assert [vision.judge_photo(router, photo()) for _ in range(2)] == [vision.FAILED] * 2
    assert len(web.sent) == 1


@pytest.mark.tc("UT-GEN-009")
def test_a_fake_run_never_sends_a_photo(web):
    assert vision.judge_photo(settings(fake=True, **BOTH), photo()) == vision.OFF
    assert web.sent == []


@pytest.mark.tc("UT-GEN-002")
def test_openrouter_is_asked_for_json_and_its_text_returned(web):
    web.answers = [(200, {"choices": [{"message": {"content": "{}", "reasoning": "hm"}}]})]

    assert llm.OpenRouterProvider("key", "x:free").complete("write") == "{}"

    [(url, headers, body)] = web.sent
    assert url == "https://openrouter.ai/api/v1/chat/completions"
    assert headers == {"Authorization": "Bearer key"}
    assert (body["model"], body["response_format"]) == ("x:free", {"type": "json_object"})


@pytest.mark.tc("UT-GEN-006")
@pytest.mark.parametrize("body", [{"error": {"code": 502}}, {"choices": [{"message": {"content": None}}]}])
def test_an_openrouter_reply_without_text_is_a_provider_error(web, body):
    web.answers = [(200, body)]

    with pytest.raises(ProviderError, match="no text"):
        llm.OpenRouterProvider("key", "x:free").complete("write")


@pytest.mark.tc("UT-GEN-014")
def test_only_a_free_openrouter_model_is_accepted():
    with pytest.raises(ValidationError):
        settings(openrouter_model="openai/gpt-oss-120b")
