"""Provider factory for instantiating LLM adapters."""
from functools import lru_cache
from typing import Optional

from app.config import Settings, get_settings
from app.providers.base import BaseLLMProvider
from app.providers.gemini_provider import GeminiProvider
from app.providers.mock_provider import MockProvider


@lru_cache(maxsize=1)
def gemini_provider(api_key: str, model_name: str) -> GeminiProvider:
    return GeminiProvider(api_key=api_key, model_name=model_name)


def get_provider(settings: Optional[Settings] = None) -> BaseLLMProvider:
    """Get the configured provider. Mock generation is an explicit mode."""
    cfg = settings or get_settings()

    if cfg.is_gemini_active:
        return gemini_provider(cfg.GEMINI_API_KEY.strip(), cfg.GEMINI_MODEL)

    if cfg.AI_PROVIDER.strip().lower() == "mock":
        return MockProvider(model_name="sandesh-mock-engine-v1")
    raise ValueError("Configure Gemini with an API key, or select mock for local testing.")
