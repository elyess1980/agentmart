"""Shared test setup.

No test may reach the real LLM. Verification is disabled for every test;
a test that needs it overrides the get_answer_verifier dependency with a
fake verifier.
"""

import pytest

from core.config import settings


@pytest.fixture(autouse=True)
def disable_llm_verification(monkeypatch):
    monkeypatch.setattr(settings, "llm_verify_answers", False)
