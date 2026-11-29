"""Health check router for SANDESH AI Service."""
from fastapi import APIRouter, Depends, status

from app.config import Settings, get_settings
from app.limiter import RateLimiter, get_rate_limiter
from app.providers.factory import get_provider
from app.schemas.health import HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Service Health Check",
    description="Check the operational status of the AI service, active AI provider, and Redis connection.",
)
async def health_check(
    settings: Settings = Depends(get_settings),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> HealthResponse:
    """Return runtime health status and infrastructure dependencies."""
    provider = get_provider(settings)
    redis_ok = limiter.ping_redis()

    service_status = "degraded" if provider.provider_name == "gemini" and not redis_ok else "healthy"

    return HealthResponse(
        status=service_status,
        service=settings.AI_SERVICE_NAME,
        provider=provider.provider_name,
        model=provider.model_name,
        redis="connected" if redis_ok else "disconnected",
        version="1.0.0",
    )
