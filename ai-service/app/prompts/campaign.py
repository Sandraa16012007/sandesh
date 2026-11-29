"""
Campaign generation prompts and system instructions for SANDESH.
Aligned with India public communication standards and SANDESH placeholder engine.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from app.schemas.generation import CampaignCategoryEnum, DeliveryChannelEnum, GenerateCampaignRequest, PromptType

# The 10 standard SANDESH placeholders (PRD Day 5 / apps.templates.services)
SANDESH_SUPPORTED_PLACEHOLDERS = [
    "recipient_name",
    "email",
    "city",
    "district",
    "state",
    "preferred_language",
    "department",
    "organization_name",
    "campaign_title",
    "contact_info",
]

SYSTEM_CAMPAIGN_PROMPT = """You are SANDESH AI, an expert civic and public-sector communication strategist for India.
Your task is to generate clear, accessible, empathetic, and actionable campaign communications in English.

Guidelines:
1. PUBLIC INTEREST FOCUS: Keep messaging truthful, authoritative, helpful, and free of jargon or exaggerated claims.
2. PERSONALIZATION: Integrate standard SANDESH placeholders using {{placeholder_name}} syntax where appropriate:
   - {{recipient_name}}: Greeting or addressing the citizen (e.g. "Dear {{recipient_name}},")
   - {{district}} / {{city}} / {{state}}: Localizing announcements (e.g. "for residents in {{district}}")
   - {{department}}: Issuing body (e.g. "{{department}}")
   - {{organization_name}}: Organization (e.g. "{{organization_name}}")
   - {{contact_info}}: Helpline, email, or website (e.g. "Helpline: {{contact_info}}")
   Do NOT invent non-standard placeholders. Use only the supported_placeholders in the campaign brief.
3. SOURCE FACTS: Use supplied facts only. Never invent dates, locations, contacts, official instructions, or eligibility.
4. CHANNELS: Return exactly one variant per requested channel and follow the channel guidance.
5. STRUCTURED OUTPUT: Output strictly valid JSON matching the required schema. Do not add markdown backticks outside JSON.
"""


@dataclass(frozen=True)
class CampaignPrompt:
    version: str
    headline: str
    guidance: str


PROMPTS = {
    PromptType.AWARENESS: CampaignPrompt(
        "1", "Awareness Notice", "Explain why the issue matters and give readers one clear action. Use plain language.",
    ),
    PromptType.ANNOUNCEMENT: CampaignPrompt(
        "1", "Public Announcement", "Lead with what is happening, who it affects, and any supplied timing or location.",
    ),
    PromptType.EMERGENCY_ALERT: CampaignPrompt(
        "1", "Emergency Alert", "Lead with the known hazard, affected area and verified immediate action. Use a calm, urgent tone.",
    ),
    PromptType.EDUCATIONAL_NOTICE: CampaignPrompt(
        "1", "Education Notice", "State the opportunity or change, then explain supplied eligibility, deadlines and next steps.",
    ),
    PromptType.ORGANIZATIONAL_UPDATE: CampaignPrompt(
        "1", "Organizational Update", "Summarize the change and its effective date, who is affected, and any action required.",
    ),
}

CATEGORY_PROMPTS = {
    CampaignCategoryEnum.PUBLIC_AWARENESS: PromptType.AWARENESS,
    CampaignCategoryEnum.HEALTH_AWARENESS: PromptType.AWARENESS,
    CampaignCategoryEnum.EMERGENCY_ALERT: PromptType.EMERGENCY_ALERT,
    CampaignCategoryEnum.EDUCATIONAL_NOTIFICATION: PromptType.EDUCATIONAL_NOTICE,
    CampaignCategoryEnum.ORGANIZATIONAL_ANNOUNCEMENT: PromptType.ANNOUNCEMENT,
}

CHANNEL_HINTS = {
    DeliveryChannelEnum.EMAIL: "Formal notice with a subject, clear paragraphs and an official closing.",
    DeliveryChannelEnum.SMS: "At most 160 characters. State the core notice and action.",
    DeliveryChannelEnum.WHATSAPP: "Scannable copy with short paragraphs, emphasis and an action.",
    DeliveryChannelEnum.PUSH: "A short headline and a body of at most 100 characters.",
    DeliveryChannelEnum.WEB: "A headline and concise public-broadcast summary.",
}


def resolve_prompt(request: GenerateCampaignRequest) -> tuple[PromptType, CampaignPrompt]:
    prompt_type = request.prompt_type or CATEGORY_PROMPTS[request.category]
    return prompt_type, PROMPTS[prompt_type]


def build_campaign_prompt(request: GenerateCampaignRequest) -> str:
    """Format user prompt payload for the LLM."""
    prompt_type, template = resolve_prompt(request)
    payload = {
        "objective": request.objective,
        "category": request.category.value,
        "tone": request.tone or "informative",
        "channels": [channel.value for channel in request.channels],
        "audience_profile": request.audience_profile.model_dump() if request.audience_profile else None,
        "key_points": request.key_points or [],
        "supported_placeholders": SANDESH_SUPPORTED_PLACEHOLDERS,
    }

    hints = "\n".join(f"- {channel.value}: {CHANNEL_HINTS[channel]}" for channel in request.channels)
    return f"""Generate a structured public campaign communication.

Template: {prompt_type.value} v{template.version}
{template.guidance}

Channel guidance:
{hints}

Campaign brief:
{json.dumps(payload, indent=2, ensure_ascii=False)}
"""
