"""Minimal Groq client using the OpenAI-compatible chat endpoint.

Behaviour:
- a persistent daily quota is reserved before every network attempt;
- the primary model is tried first;
- on rate limit, server error, timeout or network error, the fallback model
  is tried once and consumes a second quota reservation;
- authentication errors are never retried;
- the API key is never printed or included in error messages.
"""

from collections.abc import Callable
from dataclasses import dataclass

import httpx

from core.config import settings

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
_RETRYABLE = {429, 500, 502, 503, 504}


class LLMError(Exception):
    """The LLM call failed."""


class LLMNotConfigured(LLMError):
    """The key or model is missing in .env."""


class LLMQuotaExceeded(LLMError):
    """The local daily quota has been reached."""


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    used_fallback: bool
    prompt_tokens: int
    completion_tokens: int


class GroqClient:
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        fallback_model: str | None = None,
        timeout: float | None = None,
        transport: httpx.BaseTransport | None = None,
        quota_reserver: Callable[[], bool] | None = None,
    ) -> None:
        self.api_key = settings.llm_api_key if api_key is None else api_key
        self.model = model or settings.llm_model
        self.fallback_model = fallback_model or settings.llm_fallback_model
        self.timeout = timeout or settings.llm_timeout_seconds
        self._transport = transport

        if quota_reserver is None:
            from llm.quota import reserve_configured_call

            self._quota_reserver = reserve_configured_call
        else:
            self._quota_reserver = quota_reserver

    def _post(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int,
    ) -> httpx.Response:
        if not self._quota_reserver():
            raise LLMQuotaExceeded(
                f"Local daily Groq limit reached "
                f"({settings.llm_daily_call_limit} attempts per UTC day)."
            )

        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0,
            "max_completion_tokens": max_tokens,
            "reasoning_effort": "low",
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}

        with httpx.Client(
            timeout=self.timeout,
            transport=self._transport,
        ) as client:
            return client.post(
                GROQ_URL,
                json=payload,
                headers=headers,
            )

    @staticmethod
    def _parse(
        response: httpx.Response,
        model: str,
        used_fallback: bool,
    ) -> LLMResult:
        data = response.json()
        text = data["choices"][0]["message"].get("content") or ""
        usage = data.get("usage") or {}

        return LLMResult(
            text=text.strip(),
            model=model,
            used_fallback=used_fallback,
            prompt_tokens=int(usage.get("prompt_tokens", 0)),
            completion_tokens=int(usage.get("completion_tokens", 0)),
        )

    def chat(
        self,
        messages: list[dict],
        max_tokens: int = 300,
    ) -> LLMResult:
        if not self.api_key or self.model == "not_configured":
            raise LLMNotConfigured(
                "LLM_API_KEY or LLM_MODEL is missing in .env"
            )

        attempts = [(self.model, False)]

        if self.fallback_model and self.fallback_model not in (
            "not_configured",
            self.model,
        ):
            attempts.append((self.fallback_model, True))

        last_error = "no attempt"

        for model, is_fallback in attempts:
            try:
                response = self._post(model, messages, max_tokens)
            except LLMQuotaExceeded:
                raise
            except httpx.TimeoutException:
                last_error = f"timeout on {model}"
                continue
            except httpx.HTTPError as exc:
                last_error = (
                    f"network error on {model}: {type(exc).__name__}"
                )
                continue

            if response.status_code == 200:
                return self._parse(response, model, is_fallback)

            if response.status_code in (401, 403):
                raise LLMError(
                    f"Groq refused the API key "
                    f"(HTTP {response.status_code}). "
                    "Check LLM_API_KEY in .env."
                )

            if response.status_code in _RETRYABLE:
                last_error = f"HTTP {response.status_code} on {model}"
                continue

            raise LLMError(
                f"HTTP {response.status_code} on {model}: "
                f"{response.text[:200]}"
            )

        raise LLMError(f"All models failed: {last_error}")