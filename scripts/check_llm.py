"""Make ONE real call to Groq to check the key and the model.

Consumes 1 request from the daily free quota. Never prints the key.
"""

from core.config import settings
from llm.client import GroqClient, LLMError


def main() -> None:
    print("AgentMart LLM check")
    print("-" * 40)
    print(f"provider : {settings.llm_provider}")
    print(f"model    : {settings.llm_model}")
    print(f"fallback : {settings.llm_fallback_model}")
    print(f"key set  : {bool(settings.llm_api_key)}")
    print("-" * 40)

    try:
        result = GroqClient().chat(
            [{"role": "user", "content": "Reply with exactly: AgentMart LLM ready"}],
            max_tokens=200,
        )
    except LLMError as exc:
        print(f"FAILED: {exc}")
        raise SystemExit(1) from exc

    print(f"answer        : {result.text}")
    print(f"model used    : {result.model}")
    print(f"used fallback : {result.used_fallback}")
    print(f"tokens        : {result.prompt_tokens} in / {result.completion_tokens} out")
    print("-" * 40)
    print("LLM connection OK (1 request consumed).")


if __name__ == "__main__":
    main()