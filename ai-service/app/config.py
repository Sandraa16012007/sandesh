"""
Configuration settings for SANDESH AI Service.
Loads configuration from environment variables or .env file.
"""
from typing import Literal, Optional
from functools import lru_cache
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.schemas.quality import QualityPolicy


class Settings(BaseSettings):
    """Application settings for AI Service."""

    # Server settings
    AI_SERVICE_HOST: str = "0.0.0.0"
    AI_SERVICE_PORT: int = 8001
    AI_SERVICE_NAME: str = "sandesh-ai-service"
    APP_ENV: str = "development"

    # Security: internal service-to-service authentication token
    AI_SERVICE_TOKEN: str = "sandesh-ai-service-token-dev-secret"

    # AI Provider settings: "gemini" or "mock"
    AI_PROVIDER: str = "mock"

    AI_TRANSLATION_PROVIDER: Literal["indictrans2", "mock"] = "indictrans2"
    AI_TRANSLATION_CONCURRENCY: int = Field(1, ge=1, le=1)
    AI_TRANSLATION_EN_INDIC_REVISION: str = "main"
    AI_TRANSLATION_INDIC_EN_REVISION: str = "main"
    AI_SENTIMENT_USE_MODEL: bool = True
    AI_QUALITY_POLICY: QualityPolicy = Field(default_factory=QualityPolicy)

    # Gemini settings
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-3.1-flash-lite"

    # Redis settings (Database 3 reserved for AI service cache & rate limiting)
    REDIS_URL: str = "redis://redis:6379/3"

    # Rate limiting: 2 Gemini API attempts per rolling 60 seconds
    GEMINI_RATE_LIMIT_ATTEMPTS: int = Field(2, ge=1, le=2)
    GEMINI_RATE_LIMIT_WINDOW_SECONDS: int = Field(60, ge=60)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    @model_validator(mode="after")
    def require_production_service_token(self):
        if self.APP_ENV.lower() in {"prod", "production"} and (
            len(self.AI_SERVICE_TOKEN) < 32 or self.AI_SERVICE_TOKEN == "sandesh-ai-service-token-dev-secret"
        ):
            raise ValueError("Set a dedicated AI_SERVICE_TOKEN of at least 32 characters in production.")
        return self

    @property
    def is_gemini_active(self) -> bool:
        """Return True if Gemini provider is configured and has an API key."""
        return self.AI_PROVIDER.strip().lower() == "gemini" and bool((self.GEMINI_API_KEY or "").strip())


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
