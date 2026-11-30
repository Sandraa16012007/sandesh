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

from app.prompts.campaign import (
    SANDESH_SUPPORTED_PLACEHOLDERS,
    SYSTEM_CAMPAIGN_PROMPT,
    build_campaign_prompt,
    resolve_prompt,
)
from app.providers.base import BaseLLMProvider
from app.schemas.generation import (
    ChannelVariant,
    DeliveryChannelEnum,
    GeminiDraft,
    GenerateCampaignRequest,
    GenerateCampaignResponse,
)
from app.schemas.tone import GeminiStyleSelection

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
                http_options=types.HttpOptions(
                    api_version="v1beta",
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        return self._client

    def _call_gemini_sync(self, prompt: str) -> str:
        """Execute synchronous call to Google GenAI in thread worker."""
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_CAMPAIGN_PROMPT,
            temperature=0.3,
            response_mime_type="application/json",
            response_schema=GeminiDraft,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        response = self.client.models.generate_content(
            model=self._model_name,
            contents=prompt,
            config=config,
        )
        if not response or not response.text:
            raise RuntimeError("Empty response received from Gemini API.")
        return response.text

    def choose_style_rules(self, category: str, language: str, edits: dict[str, str]) -> list[str]:
        """Choose from a bounded catalogue without exposing the draft or audience data."""
        response = self.client.models.generate_content(
            model=self._model_name,
            contents=json.dumps({"category": category, "language": language, "eligible_edits": edits}),
            config=types.GenerateContentConfig(
                system_instruction="Select applicable style edits for this campaign category. Return only eligible edit IDs.",
                temperature=0,
                max_output_tokens=512,
                response_mime_type="application/json",
                response_schema=GeminiStyleSelection,
                http_options=types.HttpOptions(timeout=15000, retry_options=types.HttpRetryOptions(attempts=1)),
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            ),
        )
        selection = GeminiStyleSelection.model_validate_json(response.text or "").rules
        if len(selection) != len(set(selection)) or not set(selection) <= edits.keys():
            raise ValueError("Gemini returned invalid style edit IDs.")
        return [code for code in edits if code in selection]

    async def generate_campaign(
        self, request: GenerateCampaignRequest
    ) -> GenerateCampaignResponse:
        start_time = time.time()
        user_prompt = build_campaign_prompt(request)
        prompt_type, template = resolve_prompt(request)

        # Run the synchronous API call in asyncio threadpool to avoid blocking event loop
        try:
            raw_json_str = await asyncio.to_thread(self._call_gemini_sync, user_prompt)
        except Exception as exc:
            logger.error("Gemini API invocation failed (%s)", type(exc).__name__)
            raise RuntimeError("Gemini API generation failed.") from exc

        # Parse JSON
        try:
            parsed = json.loads(raw_json_str)
        except json.JSONDecodeError as exc:
            raise ValueError("Gemini returned invalid JSON.") from exc

        draft = GeminiDraft.model_validate(parsed)
        by_channel = {variant.channel: variant for variant in draft.variants}
        if len(by_channel) != len(draft.variants):
            raise ValueError("Gemini returned duplicate channel variants.")
        variants: list[ChannelVariant] = []
        for channel in request.channels:
            variant = by_channel.get(channel)
            content = variant.content if variant else draft.content
            subject = variant.subject if variant else None
            if channel in (DeliveryChannelEnum.EMAIL, DeliveryChannelEnum.PUSH, DeliveryChannelEnum.WEB):
                subject = subject or draft.subject
            limit = {DeliveryChannelEnum.SMS: 160, DeliveryChannelEnum.PUSH: 100}.get(channel, 10000)
            content = content[:limit].rstrip()
            if content.rfind("{{") > content.rfind("}}"):
                content = content.rsplit("{{", 1)[0].rstrip()
            variants.append(ChannelVariant(channel=channel, subject=subject, content=content, char_count=len(content)))

        texts = [draft.campaign_title, draft.subject, draft.content]
        for variant in variants:
            texts.extend((variant.subject or "", variant.content))
        placeholders = GenerateCampaignResponse.extract_placeholders(" ".join(texts))
        if set(placeholders).difference(SANDESH_SUPPORTED_PLACEHOLDERS):
            raise ValueError("Gemini returned unsupported placeholders.")

        elapsed = time.time() - start_time

        return GenerateCampaignResponse(
            campaign_title=draft.campaign_title,
            subject=draft.subject,
            content=draft.content,
            variants=variants,
            placeholders=placeholders,
            category=request.category,
            estimated_reading_time_seconds=draft.estimated_reading_time_seconds or max(15, len(draft.content.split()) // 3),
            provider=self.provider_name,
            model=self.model_name,
            prompt_type=prompt_type,
            prompt_version=template.version,
            metadata={
                "latency_seconds": round(elapsed, 4),
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            },
        )
