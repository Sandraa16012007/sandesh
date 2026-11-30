from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.generation import CampaignCategoryEnum, DeliveryChannelEnum

QualityLanguage = Literal["en", "hi", "bn", "mr", "te", "ta", "gu", "ur", "kn", "or", "ml", "pa", "as"]
FindingStatus = Literal["PASS", "WARNING", "BLOCKED"]
RiskStatus = Literal["WARNING", "BLOCKED"]
Text = Annotated[str, StringConstraints(max_length=10000)]
Placeholder = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_]{1,64}$")]


class QualityPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    primary_body_limit: int = Field(5000, ge=1, le=5000)
    subject_limit: int = Field(200, ge=1, le=200)
    email_body_limit: int = Field(5000, ge=1, le=5000)
    sms_body_limit: int = Field(160, ge=1, le=160)
    whatsapp_body_limit: int = Field(1024, ge=1, le=5000)
    push_body_limit: int = Field(100, ge=1, le=100)
    web_body_limit: int = Field(5000, ge=1, le=10000)
    sentence_word_limit: int = Field(35, ge=5, le=200)
    unsupported_claims: RiskStatus = "WARNING"
    sensitive_category: RiskStatus = "WARNING"
    unsafe_health_wording: RiskStatus = "BLOCKED"
    unsafe_emergency_wording: RiskStatus = "BLOCKED"
    possible_contact_data: RiskStatus = "WARNING"
    possible_identity_data: RiskStatus = "BLOCKED"


class QualityVariant(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: DeliveryChannelEnum
    subject: Text | None = None
    content: Text = ""


class QualityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: QualityLanguage
    category: CampaignCategoryEnum
    campaign_title: Text = ""
    subject: Text = ""
    content: Text = ""
    variants: list[QualityVariant] = Field(default_factory=list, max_length=len(DeliveryChannelEnum))
    allowed_placeholders: list[Placeholder] | None = Field(default=None, max_length=64)


class QualityFinding(BaseModel):
    code: str
    status: FindingStatus
    field: str
    reason: str
    recommendation: str


class QualityReport(BaseModel):
    language: QualityLanguage
    status: FindingStatus
    policy_fingerprint: str
    findings: list[QualityFinding]
