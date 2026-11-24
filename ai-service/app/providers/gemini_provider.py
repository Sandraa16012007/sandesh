"""
Gemini LLM Provider adapter using google-genai SDK.
Handles prompt construction, JSON mode calling, rate limiting integration,
and schema validation.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Optional

from google import genai
from google.genai import types

from app.prompts.campaign import SYSTEM_CAMPAIGN_PROMPT, build_campaign_prompt
from app.providers.base import BaseLLMProvider
from app.schemas.generation import (
    ChannelVariant,
    DeliveryChannelEnum,
    GenerateCampaignRequest,
    GenerateCampaignResponse,
)

logger = logging.getLogger(__name__)


class GeminiProvider(BaseLLMProvider):
    """Google Gemini adapter via official google-genai SDK."""

    def __init__(self, api_key: str, model_name: str = "gemini-2.5-flash"):
        if not api_key:
            raise ValueError("GEMINI_API_KEY must be provided for GeminiProvider.")
        self._api_key = api_key
        self._model_name = model_name
        self._client: Optional[genai.Client] = None

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def client(self) -> genai.Client:
        """Lazy initialization of google-genai Client with v1beta API version."""
        if self._client is None:
            self._client = genai.Client(
                api_key=self._api_key,
                http_options=types.HttpOptions(api_version="v1beta"),
            )
        return self._client

    def _call_gemini_sync(self, prompt: str) -> str:
        """Execute synchronous call to Google GenAI in thread worker."""
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_CAMPAIGN_PROMPT,
            temperature=0.3,
            response_mime_type="application/json",
        )
        response = self.client.models.generate_content(
            model=self._model_name,
            contents=prompt,
            config=config,
        )
        if not response or not response.text:
            raise RuntimeError("Empty response received from Gemini API.")
        return response.text

    async def generate_campaign(
        self, request: GenerateCampaignRequest
    ) -> GenerateCampaignResponse:
        start_time = time.time()
        user_prompt = build_campaign_prompt(request)

        # Run the synchronous API call in asyncio threadpool to avoid blocking event loop
        try:
            raw_json_str = await asyncio.to_thread(self._call_gemini_sync, user_prompt)
        except Exception as exc:
            logger.error("Gemini API invocation failed: %s", exc)
            raise RuntimeError(f"Gemini API generation failed: {exc}") from exc

        # Parse JSON
        try:
            parsed = json.loads(raw_json_str)
        except json.JSONDecodeError as exc:
            logger.error("Failed to parse Gemini output as JSON: %s. Output: %s", exc, raw_json_str)
            raise ValueError(f"Gemini returned invalid JSON: {exc}") from exc

        # Extract fields
        title = parsed.get("campaign_title", f"{request.category.value} Notice")
        subject = parsed.get("subject", title)
        content = parsed.get("content", request.objective)
        reading_time = parsed.get("estimated_reading_time_seconds") or max(15, int(len(content.split()) / 3))

        raw_variants = parsed.get("variants", [])
        variants: list[ChannelVariant] = []
        for v in raw_variants:
            try:
                ch_name = v.get("channel", "").upper()
                ch_enum = DeliveryChannelEnum(ch_name)
                v_content = v.get("content", "")
                variants.append(
                    ChannelVariant(
                        channel=ch_enum,
                        subject=v.get("subject"),
                        content=v_content,
                        char_count=len(v_content),
                    )
                )
            except Exception as e:
                logger.warning("Skipping malformed variant %s: %s", v, e)

        # Ensure all requested channels have a variant
        existing_channels = {v.channel for v in variants}
        for req_ch in (request.channels or []):
            if req_ch not in existing_channels:
                # Fallback variant derived from master content
                variants.append(
                    ChannelVariant(
                        channel=req_ch,
                        subject=subject if req_ch in (DeliveryChannelEnum.EMAIL, DeliveryChannelEnum.WEB) else None,
                        content=content[:155] if req_ch == DeliveryChannelEnum.SMS else content,
                        char_count=len(content[:155] if req_ch == DeliveryChannelEnum.SMS else content),
                    )
                )

        combined_text = content + " " + " ".join(v.content for v in variants)
        placeholders = GenerateCampaignResponse.extract_placeholders(combined_text)

        elapsed = time.time() - start_time

        return GenerateCampaignResponse(
            campaign_title=title,
            subject=subject,
            content=content,
            variants=variants,
            placeholders=placeholders,
            category=request.category,
            estimated_reading_time_seconds=reading_time,
            provider=self.provider_name,
            model=self.model_name,
            metadata={
                "latency_seconds": round(elapsed, 4),
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            },
        )
