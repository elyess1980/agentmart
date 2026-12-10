"""Tests for the LLM answer verifier. No network: a fake Groq is injected."""

import json

import httpx

from llm.client import GroqClient
from llm.verifier import verify_answer

QUESTION = "What triggers an unplanned quality audit?"
ANSWER = "An unplanned audit is triggered by a major customer complaint."
SNIPPETS = ["An unplanned audit is triggered by a major customer complaint."]


def _fake_groq(verdict_text: str) -> GroqClient:
    def handler(request):
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": verdict_text}}],
                "usage": {"prompt_tokens": 50, "completion_tokens": 3},
            },
        )

    return GroqClient(
        api_key="gsk_fake_test_key",
        model="openai/gpt-oss-120b",
        fallback_model="openai/gpt-oss-20b",
        timeout=5,
        transport=httpx.MockTransport(handler),
        quota_reserver=lambda: True,
    )


def _failing_groq() -> GroqClient:
    def handler(request):
        return httpx.Response(500, json={"error": "server error"})

    return GroqClient(
        api_key="gsk_fake_test_key",
        model="openai/gpt-oss-120b",
        fallback_model="openai/gpt-oss-20b",
        timeout=5,
        transport=httpx.MockTransport(handler),
        quota_reserver=lambda: True,
    )


def test_supported_answer_passes():
    verdict = verify_answer(QUESTION, ANSWER, SNIPPETS, client=_fake_groq("PASS"))

    assert verdict.passed is True
    assert verdict.checked_by_llm is True


def test_unsupported_answer_fails_with_reason():
    verdict = verify_answer(
        QUESTION,
        "Audits happen every leap year.",
        SNIPPETS,
        client=_fake_groq("FAIL: the sources do not mention leap years"),
    )

    assert verdict.passed is False
    assert verdict.checked_by_llm is True
    assert "leap year" in verdict.reason.lower()


def test_no_citations_fails_without_calling_llm():
    verdict = verify_answer(QUESTION, ANSWER, [], client=_fake_groq("PASS"))

    assert verdict.passed is False
    assert verdict.checked_by_llm is False


def test_llm_error_fails_open_and_bills():
    verdict = verify_answer(QUESTION, ANSWER, SNIPPETS, client=_failing_groq())

    assert verdict.passed is True
    assert verdict.checked_by_llm is False


def test_unexpected_output_is_treated_as_fail():
    verdict = verify_answer(
        QUESTION, ANSWER, SNIPPETS, client=_fake_groq("I am not sure about this")
    )

    assert verdict.passed is False
    assert verdict.checked_by_llm is True