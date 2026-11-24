"""Prompt templates for SANDESH AI Service."""
from app.prompts.campaign import (
    SYSTEM_CAMPAIGN_PROMPT,
    build_campaign_prompt,
    SANDESH_SUPPORTED_PLACEHOLDERS,
)

__all__ = [
    "SYSTEM_CAMPAIGN_PROMPT",
    "build_campaign_prompt",
    "SANDESH_SUPPORTED_PLACEHOLDERS",
]
