"""
Deterministic mock AI provider for testing and offline development.
Generates structured, realistic public campaign communications without external API calls.
"""
from __future__ import annotations

import time
from typing import List

from app.prompts.campaign import resolve_prompt
from app.providers.base import BaseLLMProvider
from app.schemas.generation import (
    CampaignCategoryEnum,
    ChannelVariant,
    DeliveryChannelEnum,
    GenerateCampaignRequest,
    GenerateCampaignResponse,
    PromptType,
)


class MockProvider(BaseLLMProvider):
    """Deterministic mock provider delivering high-fidelity test responses."""

    def __init__(self, model_name: str = "sandesh-mock-engine-v1"):
        self._model_name = model_name

    @property
    def provider_name(self) -> str:
        return "mock"

    @property
    def model_name(self) -> str:
        return self._model_name

    async def generate_campaign(
        self, request: GenerateCampaignRequest
    ) -> GenerateCampaignResponse:
        start_time = time.time()
        category = request.category
        objective = request.objective.strip()
        audience = request.audience_profile
        prompt_type, template = resolve_prompt(request)

        target = audience.target_group if (audience and audience.target_group) else "Citizens"
        location = audience.location if (audience and audience.location) else "your district"

        if prompt_type == PromptType.AWARENESS and category == CampaignCategoryEnum.HEALTH_AWARENESS:
            title = "Community Health Notice: " + objective[:40].rstrip(".")
            subject = f"Important Health Advisory for {location}: {objective[:50]}"
            content = (
                f"Dear {{{{recipient_name}}}},\n\n"
                f"The {{{{department}}}} is issuing an important health update for all {target.lower()} in {{{{district}}}}, {{{{state}}}}.\n\n"
                f"Objective: {objective}\n\n"
                f"Key Action Items:\n"
                f"• Follow preventive guidelines shared by local medical authorities.\n"
                f"• Visit your nearest primary health center in {{{{district}}}} if you need assistance.\n"
                f"• Stay informed through official updates from {{{{organization_name}}}}.\n\n"
                f"For emergency support, contact Helpline: {{{{contact_info}}}}.\n\n"
                f"Issued in public interest by {{{{department}}}}, {{{{organization_name}}}}."
            )
        elif prompt_type == PromptType.EMERGENCY_ALERT:
            title = "EMERGENCY ALERT: " + objective[:40].rstrip(".")
            subject = f"URGENT ALERT: {objective[:50]} for {{{{district}}}}"
            content = (
                f"URGENT NOTICE FOR {{{{district}}}}, {{{{state}}}}.\n\n"
                f"Dear {{{{recipient_name}}}},\n\n"
                f"Alert from {{{{department}}}}: {objective}\n\n"
                f"Follow updates from {{{{department}}}}. For current information, contact {{{{contact_info}}}}.\n\n"
                f"Authorized by {{{{department}}}}, {{{{organization_name}}}}."
            )
        elif prompt_type == PromptType.AWARENESS:
            title = "Public Advisory: " + objective[:40].rstrip(".")
            subject = f"Citizen Information: {objective[:50]}"
            content = (
                f"Dear {{{{recipient_name}}}},\n\n"
                f"{{{{organization_name}}}} invites all {target.lower()} of {{{{city}}}}, {{{{district}}}} to participate in our civic initiative.\n\n"
                f"{objective}\n\n"
                f"Together, we can build a stronger and cleaner community. For more information, visit our portal or contact {{{{contact_info}}}}.\n\n"
                f"Warm regards,\n{{{{department}}}}, {{{{organization_name}}}}"
            )
        elif prompt_type == PromptType.EDUCATIONAL_NOTICE:
            title = "Education Update: " + objective[:40].rstrip(".")
            subject = f"Educational Notification: {objective[:50]}"
            content = (
                f"Dear {{{{recipient_name}}}},\n\n"
                f"The {{{{department}}}} is pleased to announce an educational initiative for {target.lower()} in {{{{district}}}}.\n\n"
                f"Details: {objective}\n\n"
                f"Please ensure all required documents are prepared. Contact {{{{contact_info}}}} for guidance.\n\n"
                f"Best wishes,\n{{{{department}}}}, {{{{organization_name}}}}"
            )
        elif prompt_type == PromptType.ORGANIZATIONAL_UPDATE:
            title = f"Organizational Update: {objective[:40].rstrip('.')}"
            subject = f"Update from {{{{organization_name}}}}: {objective[:50]}"
            content = (
                f"Dear {{{{recipient_name}}}},\n\n"
                f"{{{{organization_name}}}} shares this update for {target.lower()} in {location}.\n\n"
                f"{objective}\n\n"
                f"For questions, contact {{{{department}}}} at {{{{contact_info}}}}."
            )
        else:
            title = "Official Notice: " + objective[:40].rstrip(".")
            subject = f"Official Announcement: {objective[:50]}"
            content = (
                f"Dear {{{{recipient_name}}}},\n\n"
                f"This is an official announcement from {{{{organization_name}}}} regarding {objective}.\n\n"
                f"Applicable to all residents and partners in {{{{district}}}}, {{{{state}}}}.\n"
                f"For any queries, please reach out via {{{{contact_info}}}}.\n\n"
                f"Issued by: {{{{department}}}}"
            )

        if request.prompt_type:
            title = f"{template.headline}: {objective[:40].rstrip('.')}"
            subject = f"{template.headline}: {objective[:50]}"

        # Generate channel variants
        variants: List[ChannelVariant] = []
        for channel in request.channels:
            if channel == DeliveryChannelEnum.SMS:
                # SMS must be strictly concise (<160 chars)
                sms_body = f"SANDESH Alert: {objective[:85].rstrip()}... Details: {{{{contact_info}}}}."
                variants.append(
                    ChannelVariant(
                        channel=DeliveryChannelEnum.SMS,
                        subject=None,
                        content=sms_body[:159],
                        char_count=len(sms_body[:159]),
                    )
                )
            elif channel == DeliveryChannelEnum.WHATSAPP:
                wa_body = (
                    f"📢 *{{{{organization_name}}}} Announcement*\n\n"
                    f"Hello {{{{recipient_name}}}},\n\n"
                    f"📌 *Topic:* {objective[:100]}\n\n"
                    f"📍 *Applicable Region:* {{{{district}}}}, {{{{state}}}}\n"
                    f"📞 *Helpline:* {{{{contact_info}}}}\n\n"
                    f"Please share this official advisory with family and neighbors."
                )
                variants.append(
                    ChannelVariant(
                        channel=DeliveryChannelEnum.WHATSAPP,
                        subject=None,
                        content=wa_body,
                        char_count=len(wa_body),
                    )
                )
            elif channel == DeliveryChannelEnum.EMAIL:
                variants.append(
                    ChannelVariant(
                        channel=DeliveryChannelEnum.EMAIL,
                        subject=subject,
                        content=content,
                        char_count=len(content),
                    )
                )
            elif channel == DeliveryChannelEnum.PUSH:
                push_text = f"Notice for {{{{district}}}}: {objective[:65]}..."
                variants.append(
                    ChannelVariant(
                        channel=DeliveryChannelEnum.PUSH,
                        subject=title[:40],
                        content=push_text,
                        char_count=len(push_text),
                    )
                )
            elif channel == DeliveryChannelEnum.WEB:
                web_body = f"PUBLIC BROADCAST: {objective}\nIssued by {{{{department}}}} for {{{{district}}}}."
                variants.append(
                    ChannelVariant(
                        channel=DeliveryChannelEnum.WEB,
                        subject=title,
                        content=web_body,
                        char_count=len(web_body),
                    )
                )

        # Extract all placeholders used across master content and variants
        combined_text = content + " " + " ".join(v.content for v in variants)
        placeholders = GenerateCampaignResponse.extract_placeholders(combined_text)

        elapsed = time.time() - start_time
        reading_time = max(15, int(len(content.split()) / 3))

        return GenerateCampaignResponse(
            campaign_title=title,
            subject=subject,
            content=content,
            variants=variants,
            placeholders=placeholders,
            category=category,
            estimated_reading_time_seconds=reading_time,
            provider=self.provider_name,
            model=self.model_name,
            prompt_type=prompt_type,
            prompt_version=template.version,
            metadata={
                "mock": True,
                "latency_seconds": round(elapsed, 4),
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            },
        )
