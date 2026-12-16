"""Health check router for SANDESH AI Service."""
from fastapi import APIRouter, Depends, status

from app.config import Settings, get_settings
from app.limiter import RateLimiter, get_rate_limiter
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
    provider = settings.AI_PROVIDER.strip().lower()
    redis_ok = limiter.ping_redis()

    ready = provider == "mock" or (settings.is_gemini_active and redis_ok)

    return HealthResponse(
        status="healthy" if ready else "degraded",
        service=settings.AI_SERVICE_NAME,
        provider=provider,
        model="sandesh-mock-engine-v1" if provider == "mock" else settings.GEMINI_MODEL,
        redis="connected" if redis_ok else "disconnected",
        version="1.0.0",
    )
