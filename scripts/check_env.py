"""Check that configuration loads correctly.

Prints a safe summary. Never prints secret values.
"""

from core.config import settings


def mask(value: str) -> str:
    if not value:
        return "(empty)"
    return "set (hidden)"


def main() -> None:
    print("AgentMart configuration check")
    print("-" * 32)
    print(f"environment        : {settings.environment}")
    print(f"app_name           : {settings.app_name}")
    print(f"app_host:port      : {settings.app_host}:{settings.app_port}")
    print(f"payment_mode       : {settings.payment_mode}")
    print(f"answer_price_usdc  : {settings.answer_price_usdc}")
    print(f"daily_spend_cap    : {settings.daily_spend_cap_usdc}")
    print(f"llm_provider       : {settings.llm_provider}")
    print(f"llm_api_key        : {mask(settings.llm_api_key)}")
    print(f"jwt_secret_key     : {mask(settings.jwt_secret_key)}")
    print(f"chunk_size         : {settings.chunk_size}")
    print(f"top_k              : {settings.top_k}")
    print("-" * 32)
    print("Config loaded successfully.")


if __name__ == "__main__":
    main()
