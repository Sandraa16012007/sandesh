"""
Pydantic schemas for Campaign Generation API (PRD Milestone 2 Phase 1).
"""
from __future__ import annotations

import re
from enum import Enum
from typing import Annotated, Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, StringConstraints, field_validator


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


class PromptType(str, Enum):
    AWARENESS = "awareness"
    ANNOUNCEMENT = "announcement"
    EMERGENCY_ALERT = "emergency_alert"
    EDUCATIONAL_NOTICE = "educational_notice"
    ORGANIZATIONAL_UPDATE = "organizational_update"


ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
MessageText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)]
KeyPoint = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1100)]


class AudienceProfile(BaseModel):
    """Audience demographics and targeting parameters."""
    target_group: Optional[str] = Field(None, max_length=200, description="e.g. Farmers, Senior Citizens, Youth, Students")
    location: Optional[str] = Field(None, max_length=200, description="e.g. State, District, Municipality")
    language: Literal["en"] | None = Field("en", description="English source-language code")
    additional_context: Optional[str] = Field(None, max_length=1000, description="Extra demographic context")


class GenerateCampaignRequest(BaseModel):
    """Request payload for POST /v1/generate."""
    objective: str = Field(
        ...,
        min_length=5,
        max_length=5000,
        description="Clear communication objective or purpose of the campaign",
        examples=["Notify residents about free polio vaccination camps this Sunday at all community health centers."],
    )
    category: CampaignCategoryEnum = Field(
        ...,
        description="SANDESH campaign category",
        examples=[CampaignCategoryEnum.HEALTH_AWARENESS],
    )
    prompt_type: PromptType | None = Field(None, description="Optional prompt style. Defaults to the campaign category.")
    audience_profile: Optional[AudienceProfile] = Field(
        default=None,
        description="Target audience characteristics and location",
    )
    channels: List[DeliveryChannelEnum] = Field(
        default=[DeliveryChannelEnum.EMAIL, DeliveryChannelEnum.SMS, DeliveryChannelEnum.WHATSAPP],
        max_length=len(DeliveryChannelEnum),
        description="Channels to generate tailored message variants for",
    )
    tone: Optional[str] = Field(
        "informative",
        max_length=50,
        description="Tone of communication: informative, urgent, empathetic, formal, or encouraging",
    )
    key_points: Optional[List[KeyPoint]] = Field(
        default=None,
        max_length=10,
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


    @field_validator("channels", mode="before")
    @classmethod
    def default_channels(cls, value):
        if value is None or value == []:
            return [DeliveryChannelEnum.EMAIL, DeliveryChannelEnum.SMS, DeliveryChannelEnum.WHATSAPP]
        return value

    @field_validator("channels")
    @classmethod
    def unique_channels(cls, channels):
        if len(channels) != len(set(channels)):
            raise ValueError("Each channel may be requested once.")
        return channels


class DraftVariant(BaseModel):
    """A tailored message variant for a specific delivery channel."""
    channel: DeliveryChannelEnum = Field(..., description="Target delivery channel")
    subject: Optional[ShortText] = Field(None, description="Subject line for Email or title for Push/Web")
    content: MessageText = Field(..., description="Message body formatted for channel constraints")


class ChannelVariant(DraftVariant):
    char_count: int = Field(..., ge=0, description="Character count of content")


class DraftCopy(BaseModel):
    campaign_title: ShortText = Field(..., description="Suggested concise campaign title")
    subject: ShortText = Field(..., description="Primary headline or email subject line")
    content: MessageText = Field(..., description="Primary English campaign message body with {{placeholders}}")


class GeminiDraft(DraftCopy):
    variants: list[DraftVariant] = Field(default_factory=list, max_length=len(DeliveryChannelEnum))
    estimated_reading_time_seconds: int | None = Field(None, ge=1)


class GenerateCampaignResponse(DraftCopy):
    """Response payload for POST /v1/generate."""
    variants: List[ChannelVariant] = Field(
        default_factory=list,
        max_length=len(DeliveryChannelEnum),
        description="Tailored variants for requested delivery channels",
    )
    placeholders: List[str] = Field(
        default_factory=list,
        description="List of detected {{placeholders}} used for personalization",
    )
    category: CampaignCategoryEnum = Field(..., description="Campaign category")
    estimated_reading_time_seconds: int = Field(
        ...,
        ge=1,
        description="Estimated reading time in seconds",
    )
    provider: str = Field(..., description="Provider used (gemini or mock)")
    model: str = Field(..., description="Model identifier used")
    prompt_type: PromptType
    prompt_version: str
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Execution metadata including tokens, generation latency, etc.",
    )

    @classmethod
    def extract_placeholders(cls, text: str) -> List[str]:
        """Utility to extract all {{placeholder}} names from text."""
        matches = re.findall(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", text)
        return sorted(list(set(matches)))
