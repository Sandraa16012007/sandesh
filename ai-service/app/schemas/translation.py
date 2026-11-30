import unicodedata
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Language = Literal["en", "hi", "ml", "bn", "mr"]
TextKey = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_.-]{1,50}$")]
SourceText = Annotated[str, StringConstraints(min_length=1, max_length=10000)]


def validate_unicode(text: str) -> str:
    if not text.strip() or any(
        (unicodedata.category(char) in ("Cc", "Cs") and char not in "\t\n\r")
        or char in "\ufffd\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
        or 0xFDD0 <= ord(char) <= 0xFDEF
        or ord(char) & 0xFFFF in (0xFFFE, 0xFFFF)
        for char in text
    ):
        raise ValueError("Text must contain valid, non-blank Unicode.")
    return text


class TranslationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_language: Language
    time_budget_seconds: int = Field(default=600, ge=1, le=600)
    model_revision: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    target_languages: list[Language] = Field(min_length=1, max_length=5)
    texts: dict[TextKey, SourceText] = Field(min_length=1, max_length=13)

    @field_validator("target_languages")
    @classmethod
    def unique_targets(cls, targets):
        if len(set(targets)) != len(targets):
            raise ValueError("Target languages must be unique.")
        return targets

    @field_validator("texts")
    @classmethod
    def valid_texts(cls, texts):
        if sum(map(len, texts.values())) > 62000:
            raise ValueError("The request exceeds the total text limit.")
        for value in texts.values():
            validate_unicode(value)
        return texts


class ModelVersion(BaseModel):
    id: str
    revision: str


class TranslationSuccess(BaseModel):
    language: Language
    status: Literal["ok"] = "ok"
    texts: dict[str, str]
    provider: Literal["indictrans2", "mock", "identity"]
    models: list[ModelVersion]


class TranslationFailure(BaseModel):
    language: Language
    status: Literal["error"] = "error"
    code: Literal["model_unavailable", "text_too_long", "translation_failed", "translation_timeout", "model_changed"]


class TranslationResponse(BaseModel):
    source_language: Language
    results: list[Annotated[TranslationSuccess | TranslationFailure, Field(discriminator="status")]]
