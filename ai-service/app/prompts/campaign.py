"""
Campaign generation prompts and system instructions for SANDESH.
Aligned with India public communication standards and SANDESH placeholder engine.
"""
from __future__ import annotations

import json
from typing import List
from app.schemas.generation import GenerateCampaignRequest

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
   Do NOT invent non-standard placeholders. Only use placeholders from this list.
3. CHANNEL-SPECIFIC CONSTRAINTS:
   - SMS: Must be ultra-concise, under 160 characters total, stating the core notice and action.
   - WHATSAPP: Engaging, structured with emojis, bold headers (*text*), bullet points, and clear call-to-action.
   - EMAIL: Complete formal notification with clear Subject line, polite greeting, body paragraphs, bulleted key dates/actions, and official closing.
   - PUSH: Alert headline and single snappy sentence under 100 characters.
   - WEB: Clear broadcast summary suitable for public notice boards.
4. TONE: Adapt tone (urgent for emergency, warm and accessible for health/education, formal for official announcements).
5. STRUCTURED OUTPUT: Output strictly valid JSON matching the required schema. Do not add markdown backticks outside JSON.
"""


def build_campaign_prompt(request: GenerateCampaignRequest) -> str:
    """Format user prompt payload for the LLM."""
    payload = {
        "objective": request.objective,
        "category": request.category.value,
        "tone": request.tone or "informative",
        "channels": [c.value for c in (request.channels or [])],
        "audience_profile": request.audience_profile.model_dump() if request.audience_profile else None,
        "key_points": request.key_points or [],
        "supported_placeholders": SANDESH_SUPPORTED_PLACEHOLDERS,
    }

    prompt = f"""Generate a structured public campaign communication based on these requirements:

{json.dumps(payload, indent=2)}

Output JSON schema must have:
{{
  "campaign_title": "<Concise 3-7 word title>",
  "subject": "<Compelling primary headline or email subject line>",
  "content": "<Master English message body with placeholders>",
  "estimated_reading_time_seconds": <integer seconds>,
  "variants": [
    {{
      "channel": "<EMAIL|SMS|WHATSAPP|PUSH|WEB>",
      "subject": "<Subject line or null if channel doesn't use it>",
      "content": "<Channel-specific formatted message body with placeholders>"
    }}
  ]
}}
"""
    return prompt
