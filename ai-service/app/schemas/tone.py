from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.generation import CampaignCategoryEnum
from app.schemas.translation import Language, SourceText, validate_unicode


class Copy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: SourceText
    content: SourceText

    @field_validator("subject", "content")
    @classmethod
    def clean_unicode(cls, value):
        return validate_unicode(value)


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: CampaignCategoryEnum
    language: Language
    draft_copy: Copy = Field(alias="copy")


class ToneFinding(BaseModel):
    level: Literal["low", "moderate", "high", "undetermined"]
    evidence: str
    guidance: str


class ToneReport(BaseModel):
    urgency: ToneFinding
    formality: ToneFinding
    clarity: ToneFinding
    empathy: ToneFinding
    actionable_language: ToneFinding


class Suggestion(BaseModel):
    code: str
    guidance: str
    auto_applicable: bool = False


class SentimentFinding(BaseModel):
    label: Literal["positive", "neutral", "negative", "mixed", "undetermined"]
    method: Literal["multilingual_model", "english_rules", "translated_english_rules", "unavailable"]
    confidence: float | None = Field(default=None, ge=0, le=1)
    confidence_kind: Literal["uncalibrated_model_score"] | None = None
    model: str | None = None
    revision: str | None = None
    analysis_language: Language
    limitations: list[str]


class AnalysisReport(BaseModel):
    rules_version: Literal[1] = 1
    language: Language
    sentiment: SentimentFinding
    tone: ToneReport
    suggestions: list[Suggestion]
    limitations: list[str]


class OptimizeRequest(AnalysisRequest):
    method: Literal["local", "gemini"] = "local"


class OptimizeResponse(BaseModel):
    rules_version: Literal[1] = 1
    method: Literal["local", "gemini"]
    model: str
    draft_copy: Copy = Field(alias="copy")
    applied_rules: list[str]
    before_tone: ToneReport
    after_tone: ToneReport


class GeminiStyleSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rules: list[str] = Field(min_length=1, max_length=5)
