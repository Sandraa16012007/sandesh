"""Abstract base class for LLM providers."""
from abc import ABC, abstractmethod
from app.schemas.generation import GenerateCampaignRequest, GenerateCampaignResponse


class BaseLLMProvider(ABC):
    """Abstract interface for campaign content generation."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Name of the provider (e.g. 'gemini', 'mock')."""
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Name or version of the underlying model."""
        pass

    @abstractmethod
    async def generate_campaign(
        self, request: GenerateCampaignRequest
    ) -> GenerateCampaignResponse:
        """Generate campaign message and channel variants."""
        pass
