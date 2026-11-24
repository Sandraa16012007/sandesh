"""Pydantic schema for service health status."""
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check response schema."""
    status: str = Field(..., description="Overall service status (healthy or degraded)")
    service: str = Field(default="sandesh-ai-service", description="Service identifier")
    provider: str = Field(..., description="Configured active AI provider (gemini or mock)")
    model: str = Field(..., description="Active LLM model identifier")
    redis: str = Field(..., description="Redis connection status (connected, disconnected, or mocked)")
    version: str = Field(default="1.0.0", description="API version")
