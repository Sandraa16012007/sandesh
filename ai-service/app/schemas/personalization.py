"""Internal contract for deterministic personalization of saved English copy."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.schemas.generation import CampaignCategoryEnum
from app.schemas.translation import SourceText, validate_unicode

AudienceGroup = Literal[
    "general", "students", "educators", "healthcare_workers", "farmers", "older_adults", "young_people", "employees"
]
TextField = Annotated[str, StringConstraints(
    pattern=r"^(campaign_title|subject|content|(EMAIL|SMS|WHATSAPP|PUSH|WEB)\.(subject|content))$",
)]


class PersonalizationAudience(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group: AudienceGroup
    basis: Literal["segment_filter", "aggregate", "general"]


class PersonalizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    method: Literal["local"] = "local"
    category: CampaignCategoryEnum
    audiences: list[PersonalizationAudience] = Field(min_length=1, max_length=10)
    texts: dict[TextField, SourceText] = Field(min_length=3, max_length=13)

    @field_validator("texts")
    @classmethod
    def validate_texts(cls, texts):
        if not {"campaign_title", "subject", "content"} <= texts.keys() or sum(map(len, texts.values())) > 62000:
            raise ValueError("Supply the draft title, subject, and body within the total text limit.")
        for field, value in texts.items():
            validate_unicode(value)
            if (field in {"campaign_title", "subject"} or field.endswith(".subject")) and len(value) > 200:
                raise ValueError("Titles and subjects must be at most 200 characters.")
            if field.endswith(".subject") and field.replace(".subject", ".content") not in texts:
                raise ValueError("A channel subject requires channel content.")
        return texts


class PersonalizationResult(BaseModel):
    target: int
    texts: dict[TextField, SourceText]


class PersonalizationResponse(BaseModel):
    method: Literal["local"] = "local"
    rules_version: int
    results: list[PersonalizationResult]
