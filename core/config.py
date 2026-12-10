"""Central configuration for AgentMart.

Reads settings from the .env file and validates them.
If a required value is missing or invalid, the app stops here
with a clear error instead of failing later.
"""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    environment: str = "development"
    app_name: str = "AgentMart"
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    # Databases
    database_url: str = "sqlite:///database/agentmart.sqlite"
    vector_database_url: str = "sqlite:///database/vectors.sqlite"

    # Simulated payments (v1 only)
    payment_mode: str = "simulated"
    default_buyer_balance_usdc: float = 10.00
    answer_price_usdc: float = 0.05
    daily_spend_cap_usdc: float = 1.00

    # LLM settings (no secrets committed; the real key lives only in .env)
    llm_provider: str = "not_configured"
    llm_model: str = "not_configured"
    llm_fallback_model: str = "not_configured"
    llm_api_key: str = ""
    llm_daily_call_limit: int = Field(default=100, ge=0)
    llm_timeout_seconds: float = Field(default=30.0, gt=0)
    llm_verify_answers: bool = False
    llm_verify_fail_closed: bool = False

    # Security
    jwt_secret_key: str = "change-this-in-your-local-env-only"
    admin_approval_secret: str = "change-this-in-your-local-env-only"
    rate_limit_per_minute: int = 30

    # RAG settings
    chunk_size: int = Field(default=900, ge=100)
    chunk_overlap: int = Field(default=150, ge=0)
    top_k: int = Field(default=5, ge=1)


settings = Settings()

