"""
Pydantic schemas for Campaign Generation API (PRD Milestone 2 Phase 1).
"""
from __future__ import annotations

import re
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class CampaignCategoryEnum(str, Enum):
    """The 5 standard SANDESH campaign categories (PRD 9.10)."""
    PUBLIC_AWARENESS = "PUBLIC_AWARENESS"
    HEALTH_AWARENESS = "HEALTH_AWARENESS"
    EMERGENCY_ALERT = "EMERGENCY_ALERT"
    EDUCATIONAL_NOTIFICATION = "EDUCATIONAL_NOTIFICATION"
    ORGANIZATIONAL_ANNOUNCEMENT = "ORGANIZATIONAL_ANNOUNCEMENT"


class DeliveryChannelEnum(str, Enum):
    """Supported multi-channel delivery channels."""
    EMAIL = "EMAIL"
    SMS = "SMS"
    WHATSAPP = "WHATSAPP"
    PUSH = "PUSH"
    WEB = "WEB"


class AudienceProfile(BaseModel):
    """Audience demographics and targeting parameters."""
    target_group: Optional[str] = Field(None, description="e.g. Farmers, Senior Citizens, Youth, Students")
    location: Optional[str] = Field(None, description="e.g. State, District, Municipality")
    language: Optional[str] = Field("en", description="Target language code (English 'en' for Phase 1)")
    additional_context: Optional[str] = Field(None, description="Extra demographic context")


class GenerateCampaignRequest(BaseModel):
    """Request payload for POST /v1/generate."""
    objective: str = Field(
        ...,
        min_length=5,
        max_length=1000,
        description="Clear communication objective or purpose of the campaign",
        examples=["Notify residents about free polio vaccination camps this Sunday at all community health centers."],
    )
    category: CampaignCategoryEnum = Field(
        ...,
        description="SANDESH campaign category",
        examples=[CampaignCategoryEnum.HEALTH_AWARENESS],
    )
    audience_profile: Optional[AudienceProfile] = Field(
        default=None,
        description="Target audience characteristics and location",
    )
    channels: Optional[List[DeliveryChannelEnum]] = Field(
        default=[DeliveryChannelEnum.EMAIL, DeliveryChannelEnum.SMS, DeliveryChannelEnum.WHATSAPP],
        description="Channels to generate tailored message variants for",
    )
    tone: Optional[str] = Field(
        "informative",
        description="Tone of communication: informative, urgent, empathetic, formal, or encouraging",
    )
    key_points: Optional[List[str]] = Field(
        default=None,
        description="Specific actionable points to highlight in the message",
        examples=[["Date: Sunday, Nov 30", "Time: 9 AM - 4 PM", "Bring child's immunization card"]],
    )

    @field_validator("objective")
    @classmethod
    def validate_objective(cls, v: str) -> str:
        stripped = v.strip()
        if len(stripped) < 5:
            raise ValueError("Objective must contain at least 5 meaningful characters")
        return stripped


class ChannelVariant(BaseModel):
    """A tailored message variant for a specific delivery channel."""
    channel: DeliveryChannelEnum = Field(..., description="Target delivery channel")
    subject: Optional[str] = Field(None, description="Subject line for Email or title for Push/Web")
    content: str = Field(..., description="Message body formatted for channel constraints")
    char_count: int = Field(..., description="Character count of content")


class GenerateCampaignResponse(BaseModel):
    """Response payload for POST /v1/generate."""
    campaign_title: str = Field(..., description="Suggested concise campaign title")
    subject: str = Field(..., description="Primary headline or email subject line")
    content: str = Field(..., description="Primary English campaign message body with {{placeholders}}")
    variants: List[ChannelVariant] = Field(
        default_factory=list,
        description="Tailored variants for requested delivery channels",
    )
    placeholders: List[str] = Field(
        default_factory=list,
        description="List of detected {{placeholders}} used for personalization",
    )
    category: CampaignCategoryEnum = Field(..., description="Campaign category")
    estimated_reading_time_seconds: int = Field(
        ...,
        description="Estimated reading time in seconds",
    )
    provider: str = Field(..., description="Provider used (gemini or mock)")
    model: str = Field(..., description="Model identifier used")
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Execution metadata including tokens, generation latency, etc.",
    )

    @classmethod
    def extract_placeholders(cls, text: str) -> List[str]:
        """Utility to extract all {{placeholder}} names from text."""
        matches = re.findall(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", text)
        return sorted(list(set(matches)))
