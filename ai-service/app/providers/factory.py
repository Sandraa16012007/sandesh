"""Provider factory for instantiating LLM adapters."""
from typing import Optional

from app.config import Settings, get_settings
from app.providers.base import BaseLLMProvider
from app.providers.gemini_provider import GeminiProvider
from app.providers.mock_provider import MockProvider


def get_provider(settings: Optional[Settings] = None) -> BaseLLMProvider:
    """
    Factory function returning the configured BaseLLMProvider instance.
    Uses GeminiProvider when AI_PROVIDER is 'gemini' and GEMINI_API_KEY is present.
    Defaults to MockProvider otherwise.
    """
    cfg = settings or get_settings()

    if cfg.is_gemini_active:
        return GeminiProvider(
            api_key=cfg.GEMINI_API_KEY,
            model_name=cfg.GEMINI_MODEL,
        )

    return MockProvider(model_name="sandesh-mock-engine-v1")
