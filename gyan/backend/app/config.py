"""Environment-based configuration.

All settings come from environment variables prefixed ``AETHER_`` (or a local ``.env``).
API keys (``ANTHROPIC_API_KEY``, ``GROQ_API_KEY``) are read without the prefix and held as
``SecretStr`` so they never appear in repr() or logs.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AETHER_", env_file=".env", extra="ignore")

    env: Literal["dev", "test", "prod"] = "dev"
    database_url: str = "sqlite:///./aether.db"

    # --- LLM provider -------------------------------------------------------------
    llm_provider: Literal["offline-echo", "anthropic", "groq"] = "offline-echo"
    anthropic_model: str = "claude-opus-5-5"
    anthropic_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    anthropic_max_tokens: int = 16000
    anthropic_fallbacks: Literal["default", "off"] = "default"
    anthropic_timeout_s: float = 300.0
    # Optional: read from ANTHROPIC_API_KEY in the environment or backend/.env (git-ignored).
    # SecretStr keeps it out of repr() and logs. If unset, the SDK falls back to its own
    # credential lookup (environment variable or `ant auth login` profile).
    anthropic_api_key: SecretStr | None = Field(default=None, validation_alias="ANTHROPIC_API_KEY")
    # Groq (free tier available at console.groq.com), via its OpenAI-compatible API.
    groq_api_key: SecretStr | None = Field(default=None, validation_alias="GROQ_API_KEY")
    groq_model: str = "openai/gpt-oss-120b"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_max_tokens: int = 4096
    groq_timeout_s: float = 120.0
    system_prompt: str = (
        "Gyan — Ask anything. Learn everything.. Be precise. "
        "Say plainly when you are unsure or when you have not checked something with a tool. "
        "In this phase you have no tools and no documents: never claim to have run code, "
        "opened a file, or retrieved a source."
    )

    # Prices in USD per million tokens, for *estimated* cost records only.
    price_table: dict[str, tuple[float, float]] = Field(
        default_factory=lambda: {
            "claude-opus-5-5": (4.0, 20.0),
            "claude-sonnet-5-5": (2.0, 10.0),
            "claude-haiku-5-5": (0.10, 0.50),
            "offline-echo": (0.0, 0.0),
        }
    )

    # --- Limits -------------------------------------------------------------------
    max_message_chars: int = 32_000
    max_history_messages: int = 60
    message_rate_per_minute: int = 20
    login_rate_per_minute: int = 10

    # --- Sessions / HTTP ----------------------------------------------------------
    session_cookie_name: str = "aether_session"
    session_ttl_hours: int = 24 * 7
    cookie_secure: bool = False
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    csrf_header: str = "X-Aether-Client"
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
