"""Application configuration via environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ReviewSense"
    environment: str = "development"
    debug: bool = False

    # Database (PostgreSQL in Docker/production, SQLite supported for isolated local tests)
    database_url: str = Field(
        default="sqlite:///./reviewsense_local.db",
        description="SQLAlchemy database connection string",
    )

    # Security & Auth
    jwt_secret_key: str = Field(
        default="dev-only-change-me-in-production-reviewsense-2026",
        description="JWT signing secret (must be overridden in production)",
    )
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Limits & Quotas (no arbitrary 100-review ceiling; bounded resumable batching)
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB CSV upload limit
    max_reviews_per_run: int = 50000
    batch_page_budget: int = 3
    batch_time_budget_seconds: float = 20.0
    rate_limit_requests_per_min: int = 120
    guest_daily_run_quota: int = 30

    # Marketplace Provider Keys (backend-only, optional)
    enrichednow_api_key: str = ""
    scrappa_api_key: str = ""
    apify_api_token: str = ""
    upscrape_api_key: str = ""

    # Configurable LLM Provider (Gemini OpenAI-compatible or OpenAI-compatible, optional)
    llm_api_key: str = ""
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    llm_model: str = "gemini-2.5-flash"
    llm_max_tokens: int = 700
    llm_timeout_seconds: float = 20.0

    # Worker & Demo
    worker_poll_interval_seconds: float = 1.0
    demo_seed_on_startup: bool = True

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
