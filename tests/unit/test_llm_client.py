"""Tests for the Groq client. No network: a fake transport replaces Groq."""

import json

import httpx
import pytest

from llm.client import GroqClient, LLMError, LLMNotConfigured

PRIMARY = "openai/gpt-oss-120b"
FALLBACK = "openai/gpt-oss-20b"


def _ok(model: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": f"hello from {model}"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        },
    )


def _client(handler) -> GroqClient:
    return GroqClient(
        api_key="gsk_fake_test_key",
        model=PRIMARY,
        fallback_model=FALLBACK,
        timeout=5,
        transport=httpx.MockTransport(handler),
        quota_reserver=lambda: True,
    )


def test_primary_model_answers():
    def handler(request):
        return _ok(json.loads(request.content)["model"])

    result = _client(handler).chat([{"role": "user", "content": "hi"}])

    assert result.model == PRIMARY
    assert result.used_fallback is False
    assert result.text == f"hello from {PRIMARY}"
    assert result.prompt_tokens == 10


def test_fallback_is_used_when_primary_is_rate_limited():
    def handler(request):
        model = json.loads(request.content)["model"]
        if model == PRIMARY:
            return httpx.Response(429, json={"error": "rate limited"})
        return _ok(model)

    result = _client(handler).chat([{"role": "user", "content": "hi"}])

    assert result.model == FALLBACK
    assert result.used_fallback is True


def test_bad_key_fails_without_trying_fallback():
    calls = []

    def handler(request):
        calls.append(json.loads(request.content)["model"])
        return httpx.Response(401, json={"error": "invalid key"})

    with pytest.raises(LLMError, match="refused the API key"):
        _client(handler).chat([{"role": "user", "content": "hi"}])

    assert calls == [PRIMARY]


def test_missing_key_is_reported_before_any_call():
    client = GroqClient(
    api_key="",
    model=PRIMARY,
    fallback_model=FALLBACK,
    quota_reserver=lambda: True,
)

    with pytest.raises(LLMNotConfigured):
        client.chat([{"role": "user", "content": "hi"}])