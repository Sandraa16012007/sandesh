"""
Tests for GeminiProvider adapter using mocked google-genai Client.
Verifies prompt construction, response parsing, and error handling
WITHOUT consuming any real Gemini quota.
"""
from unittest.mock import MagicMock, patch
import pytest

from app.providers.gemini_provider import GeminiProvider
from app.schemas.generation import (
    CampaignCategoryEnum,
    DeliveryChannelEnum,
    GenerateCampaignRequest,
)

MOCK_GEMINI_JSON_RESPONSE = """{
  "campaign_title": "Polio Immunization Drive 2026",
  "subject": "Ensure your child is vaccinated: Free Polio Camp this Sunday",
  "content": "Dear {{recipient_name}}, ensure your child under 5 receives polio drops at your nearest center in {{district}}.",
  "estimated_reading_time_seconds": 25,
  "variants": [
    {
      "channel": "SMS",
      "subject": null,
      "content": "Polio Drops Camp this Sun in {{district}}. Protect your child! -{{department}}"
    },
    {
      "channel": "EMAIL",
      "subject": "National Immunization Day Announcement",
      "content": "Dear {{recipient_name}}, The {{department}} reminds you of Polio Camp this Sunday."
    }
  ]
}"""


@pytest.mark.asyncio
async def test_gemini_provider_mocked_success():
    """Verify GeminiProvider parses structured JSON and extracts placeholders correctly."""
    provider = GeminiProvider(api_key="mock-api-key", model_name="gemini-2.5-flash")

    # Mock the internal _call_gemini_sync method to return synthetic JSON
    with patch.object(provider, "_call_gemini_sync", return_value=MOCK_GEMINI_JSON_RESPONSE):
        request = GenerateCampaignRequest(
            objective="Urgent polio immunization for children under 5",
            category=CampaignCategoryEnum.HEALTH_AWARENESS,
            channels=[DeliveryChannelEnum.SMS, DeliveryChannelEnum.EMAIL],
        )

        response = await provider.generate_campaign(request)

        assert response.campaign_title == "Polio Immunization Drive 2026"
        assert response.category == CampaignCategoryEnum.HEALTH_AWARENESS
        assert response.provider == "gemini"
        assert response.model == "gemini-2.5-flash"
        assert len(response.variants) == 2

        # Check placeholders extracted
        assert "recipient_name" in response.placeholders
        assert "district" in response.placeholders
        assert "department" in response.placeholders


@pytest.mark.asyncio
async def test_gemini_provider_invalid_json_handling():
    """Verify GeminiProvider raises ValueError when LLM output is malformed JSON."""
    provider = GeminiProvider(api_key="mock-api-key", model_name="gemini-2.5-flash")

    with patch.object(provider, "_call_gemini_sync", return_value="Not valid JSON"):
        request = GenerateCampaignRequest(
            objective="Urgent polio immunization for children under 5",
            category=CampaignCategoryEnum.HEALTH_AWARENESS,
        )

        with pytest.raises(ValueError) as exc_info:
            await provider.generate_campaign(request)

        assert "Gemini returned invalid JSON" in str(exc_info.value)


@pytest.mark.asyncio
async def test_gemini_provider_requires_api_key():
    """Verify GeminiProvider raises ValueError if initialized with empty API key."""
    with pytest.raises(ValueError) as exc_info:
        GeminiProvider(api_key="", model_name="gemini-2.5-flash")

    assert "GEMINI_API_KEY must be provided" in str(exc_info.value)
