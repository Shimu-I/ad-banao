"""The check of the configured AI models at start-up (REG-001), with the HTTP call replaced. No network."""

import logging
import threading

import httpx
import pytest
from fastapi.testclient import TestClient

from app import factory
from app.core.config import Settings
from app.providers import model_lists
from tests.support.plugin import make_app

KEYS = {
    "gemini_api_key": "secret-g",
    "groq_api_key": "secret-q",
    "openrouter_api_key": "secret-o",
    "cloudflare_account_id": "secret-account",
    "cloudflare_api_token": "secret-token",
}


def settings(**values):
    return Settings(_env_file=None, **values)


@pytest.fixture
def lines(monkeypatch):
    """The module's log lines as (level, text)."""
    seen = []

    class Keep(logging.Handler):
        def emit(self, record):
            seen.append((record.levelname, record.getMessage()))

    handler = Keep()
    monkeypatch.setattr(model_lists.log, "level", logging.INFO)
    model_lists.log.addHandler(handler)
    yield seen
    model_lists.log.removeHandler(handler)


@pytest.fixture
def services(monkeypatch):
    """The AI services: which models each offers, or a status or error to answer with; and the requests they got."""

    class Services:
        def __init__(self):
            self.sent, self.failure = [], None
            self.models = {name: set(models) for name, models in model_lists.models_in_use(settings(**KEYS)).items()}

        def get(self, url, *, headers, params, timeout):
            self.sent.append((url, headers))
            if isinstance(self.failure, Exception):
                raise self.failure
            request = httpx.Request("GET", url)
            if self.failure is not None:
                return httpx.Response(self.failure, json={}, request=request)
            return httpx.Response(200, json=self._list(url, params or {}), request=request)

        def _list(self, url, params):
            if "googleapis" in url:
                return {"models": [{"name": f"models/{name}"} for name in self.models["gemini"]]}
            if "cloudflare" in url:
                found = [name for name in self.models["cloudflare"] if params["search"] in name]
                return {"result": [{"id": "0", "name": name} for name in found]}
            return {"data": [{"id": name} for name in self.models["groq" if "groq" in url else "openrouter"]]}

    fake = Services()
    monkeypatch.setattr(httpx, "get", fake.get)
    return fake


@pytest.mark.tc("REG-001")
def test_the_log_says_that_every_configured_model_is_offered(services, lines):
    model_lists.log_missing_models(settings(**KEYS))

    assert [level for level, _ in lines] == ["INFO"] * 4
    text = " ".join(text for _, text in lines)
    for models in services.models.values():
        assert all(name in text for name in models)
    assert len(services.models["cloudflare"]) == 3  # words, photo check and backgrounds


@pytest.mark.tc("REG-001")
@pytest.mark.parametrize("service", ["gemini", "groq", "openrouter", "cloudflare"])
def test_a_retired_model_is_a_warning_that_names_it(services, lines, service):
    retired = sorted(services.models[service])[0]
    services.models[service].remove(retired)

    model_lists.log_missing_models(settings(**KEYS))

    assert [text for level, text in lines if level == "WARNING"] == [
        f"AI models: {service} does not offer {retired}; choose another in the settings"
    ]


@pytest.mark.tc("REG-001")
@pytest.mark.parametrize("failure", [401, 503, httpx.ConnectTimeout("no answer from secret-account")])
def test_a_list_that_cannot_be_read_is_a_warning_without_secrets(services, lines, failure):
    services.failure = failure

    model_lists.log_missing_models(settings(**KEYS))

    assert [level for level, _ in lines] == ["WARNING"] * 4
    assert all("could not be read" in text and "secret" not in text for _, text in lines)


@pytest.mark.tc("REG-001")
@pytest.mark.parametrize("body", [[], {}, {"models": None}, {"models": [{}]}, {"models": ["x"]}])
def test_an_unexpected_list_is_a_warning(monkeypatch, lines, body):
    monkeypatch.setattr(
        httpx, "get", lambda url, **_: httpx.Response(200, json=body, request=httpx.Request("GET", url))
    )

    model_lists.log_missing_models(settings(gemini_api_key="g"))

    assert [level for level, _ in lines] == ["WARNING"]


@pytest.mark.tc("REG-001")
@pytest.mark.parametrize("values", [{}, {"ai_fake": True, **KEYS}])
def test_without_a_key_or_with_the_fake_nobody_is_asked(services, lines, values):
    model_lists.log_missing_models(settings(**values))

    assert services.sent == []
    assert lines == []


@pytest.mark.tc("REG-001")
def test_only_services_with_a_key_are_asked(services, lines):
    model_lists.log_missing_models(settings(groq_api_key="q"))

    assert services.sent == [("https://api.groq.com/openai/v1/models", {"Authorization": "Bearer q"})]


@pytest.mark.tc("REG-001")
@pytest.mark.parametrize("switched_on", [True, False])
def test_the_start_does_not_wait_for_the_check(monkeypatch, switched_on):
    asked, answered = threading.Event(), threading.Event()

    def slow_check(_settings):
        asked.set()
        answered.wait(10)

    monkeypatch.setattr(factory, "log_missing_models", slow_check)
    try:
        with TestClient(make_app(settings(ai_model_check=switched_on))) as client:
            assert client.get("/health").status_code == 200
            assert asked.wait(5 if switched_on else 0.2) is switched_on
    finally:
        answered.set()
