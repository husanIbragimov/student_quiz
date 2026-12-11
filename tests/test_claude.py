import base64
import json
from contextlib import contextmanager
from decimal import Decimal
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from celery.exceptions import SoftTimeLimitExceeded

from src.core.config import settings
from src.integrations.claude.client import ClaudeClient, ClaudeError

QUIZ = {
    "title": "Matematika",
    "questions": [
        {
            "text": "2+2=?",
            "options": [{"text": "4", "is_correct": True}, {"text": "5", "is_correct": False}],
            "note": "generated",
        }
    ],
}


class FakeStream:
    def __init__(self, sdk):
        self.sdk = sdk

    def get_final_message(self):
        if self.sdk.cut_by:
            raise self.sdk.cut_by
        return self.sdk.message

    @property
    def current_message_snapshot(self):
        assert self.sdk.started  # the SDK does the same
        return self.sdk.message


class FakeSdk:
    """Stands in for anthropic.Anthropic: remembers the request, returns the given answer."""

    def __init__(self):
        self.messages = SimpleNamespace(stream=self.stream)
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self.beta_stream))
        self.request, self.used_beta, self.error = None, False, None
        self.cut_by, self.started = None, True
        self.answer(json.dumps(QUIZ))

    def answer(self, text, stop_reason="end_turn", input_tokens=1000, output_tokens=200, **usage):
        self.message = SimpleNamespace(
            content=[
                SimpleNamespace(type="thinking", thinking=""),
                SimpleNamespace(type="text", text=text),
            ],
            stop_reason=stop_reason,
            model="claude-answered",
            usage=SimpleNamespace(
                **{"cache_creation_input_tokens": None, "cache_read_input_tokens": None}
                | {"input_tokens": input_tokens, "output_tokens": output_tokens}
                | usage
            ),
        )

    @contextmanager
    def stream(self, **request):
        self.request = request
        if self.error:
            raise self.error
        yield FakeStream(self)

    def beta_stream(self, **request):
        self.used_beta = True
        return self.stream(**request)


@pytest.fixture
def sdk():
    return FakeSdk()


@pytest.fixture
def client(sdk):
    client = ClaudeClient()
    client.sdk = sdk
    return client


def test_generate(client, sdk):
    result = client.generate("qoida", "savol tuz")
    assert result.error is None
    assert result.quiz.model_dump() == QUIZ
    assert (result.model, result.input_tokens, result.output_tokens) == (
        "claude-answered",
        1000,
        200,
    )
    assert sdk.request["model"] == settings.AI_MODEL
    assert sdk.request["system"] == "qoida"
    assert sdk.request["messages"][0]["content"] == [{"type": "text", "text": "savol tuz"}]


def test_request_works_with_every_current_model(client, sdk):
    """Any of these would be rejected by at least one of the models AI_MODEL may name."""
    client.generate("s", "t")
    assert not {"temperature", "top_p", "top_k", "thinking", "fallbacks", "betas"} & set(
        sdk.request
    )


def test_schema_is_strict(client, sdk):
    client.generate("s", "t")
    schema = sdk.request["output_config"]["format"]["schema"]
    objects = [schema, *schema["$defs"].values()]
    assert len(objects) == 3
    for item in objects:
        assert item["additionalProperties"] is False
        assert set(item["required"]) == set(item["properties"])


def test_model_and_effort_come_from_settings(client, sdk, monkeypatch):
    monkeypatch.setattr(settings, "AI_MODEL", "claude-sonnet-5-5")
    monkeypatch.setattr(settings, "AI_EFFORT", "")
    client.generate("s", "t")
    assert sdk.request["model"] == "claude-sonnet-5-5"
    assert "effort" not in sdk.request["output_config"]


def test_pdf(client, sdk):
    client.generate("s", "t", pdf=b"%PDF-1")
    document, text = sdk.request["messages"][0]["content"]
    assert document["source"] == {
        "type": "base64",
        "media_type": "application/pdf",
        "data": base64.b64encode(b"%PDF-1").decode(),
    }
    assert text["text"] == "t"


@pytest.mark.parametrize(
    ("text", "stop_reason", "error"),
    [
        (json.dumps(QUIZ)[:40], "max_tokens", "ai_failed"),
        (json.dumps(QUIZ), "max_tokens", "ai_failed"),
        ("", "refusal", "refused"),
        ("bu json emas", "end_turn", "ai_failed"),
    ],
)
def test_unusable_answer_is_still_billed(client, sdk, text, stop_reason, error):
    sdk.answer(text, stop_reason)
    result = client.generate("s", "t")
    assert (result.quiz, result.error) == (None, error)
    assert result.output_tokens == 200
    assert result.cost_usd > 0


REQUEST = httpx2.Request("POST", "https://api.anthropic.com")


@pytest.mark.parametrize(
    "error",
    [
        anthropic.APIConnectionError(request=REQUEST),
        anthropic.BadRequestError("no", response=httpx2.Response(400, request=REQUEST), body=None),
    ],
)
def test_api_error(client, sdk, error):
    sdk.error = error
    with pytest.raises(ClaudeError):
        client.generate("s", "t")


@pytest.mark.parametrize(
    ("usage", "cost"),
    [
        ({"input_tokens": 100_000, "output_tokens": 10_000}, "0.015"),
        ({"input_tokens": 200_000, "output_tokens": 10_000}, "0.125"),  # the long prompt price
        ({"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 100_000}, "0.01"),
    ],
)
def test_cost(client, sdk, monkeypatch, usage, cost):
    monkeypatch.setattr(settings, "AI_INPUT_PRICE", Decimal("0.10"))
    monkeypatch.setattr(settings, "AI_OUTPUT_PRICE", Decimal("0.50"))
    monkeypatch.setattr(settings, "AI_LONG_PROMPT_TOKENS", 100_000)
    monkeypatch.setattr(settings, "AI_LONG_PRICE_FACTOR", 5)
    sdk.answer(json.dumps(QUIZ), **usage)
    assert client.generate("s", "t").cost_usd == Decimal(cost)


def test_refusal_fallback(client, sdk, monkeypatch):
    monkeypatch.setattr(settings, "AI_REFUSAL_FALLBACK", True)
    client.generate("s", "t")
    assert sdk.used_beta
    assert sdk.request["fallbacks"] == "default"


def test_is_configured(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
    assert not ClaudeClient().is_configured
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "key")
    assert ClaudeClient().is_configured


@pytest.mark.parametrize(
    "error",
    [
        anthropic.APIConnectionError(request=REQUEST),
        httpx2.RemoteProtocolError("cut"),
        SoftTimeLimitExceeded(),
    ],
)
def test_cut_answer_is_billed(client, sdk, error):
    sdk.cut_by = error
    sdk.answer("a" * 400, None, input_tokens=1000, output_tokens=1)
    result = client.generate("s", "t")
    assert (result.quiz, result.error) == (None, "ai_failed")
    assert (result.input_tokens, result.output_tokens) == (1000, 100)  # an estimate
    assert result.cost_usd > 0


def test_cut_before_the_answer_started(client, sdk):
    sdk.cut_by, sdk.started = anthropic.APIConnectionError(request=REQUEST), False
    with pytest.raises(ClaudeError):
        client.generate("s", "t")
