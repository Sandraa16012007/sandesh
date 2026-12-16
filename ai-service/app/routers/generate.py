"""
Campaign content generation router (Milestone 2 Phase 1).
Secured by internal service-token authentication.
Rate-limited by atomic Redis rolling limit (2 attempts / 60 seconds).
"""
import logging
from fastapi import APIRouter, Depends, HTTPException, status
from google.genai.errors import APIError
from httpx import RequestError, TimeoutException
from starlette.concurrency import run_in_threadpool

from app.config import Settings, get_settings
from app.limiter import RateLimiter, enforce_gemini_rate_limit, get_rate_limiter
from app.providers.base import BaseLLMProvider
from app.providers.factory import get_provider
from app.schemas.generation import (
    GenerateCampaignRequest,
    GenerateCampaignResponse,
)
from app.security import verify_service_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["AI Campaign Generation"])


@router.post(
    "/generate",
    response_model=GenerateCampaignResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate Campaign Content & Variants",
    description=(
        "Generate structured English campaign copy and multi-channel variants "
        "(Email, SMS, WhatsApp, Web Push, Web Broadcast) from a high-level objective and category. "
        "Secured via internal service token. Atomic Redis rate limiting strictly enforces maximum "
        "2 Gemini API attempts per rolling 60 seconds with no automatic retries."
    ),
    responses={
        200: {
            "description": "Campaign content successfully generated.",
            "model": GenerateCampaignResponse,
        },
        401: {
            "description": "Missing or invalid internal service authentication token.",
        },
        422: {
            "description": "Validation error in request payload.",
        },
        429: {
            "description": "Rate limit exceeded (maximum 2 attempts per rolling 60s). Includes Retry-After header.",
        },
        500: {
            "description": "Internal server error during LLM generation.",
        },
        503: {
            "description": "Upstream AI provider unavailable.",
        },
    },
)
async def generate_campaign(
    request: GenerateCampaignRequest,
    _token: str = Depends(verify_service_token),
    settings: Settings = Depends(get_settings),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> GenerateCampaignResponse:
    """Execute campaign generation through the active AI provider adapter."""
    try:
        provider: BaseLLMProvider = get_provider(settings)
    except ValueError as exc:
        raise HTTPException(503, detail={"code": "gemini_configuration"}) from exc

    # If the provider is Gemini, enforce the global Redis rate limit (2 attempts per 60s)
    if provider.provider_name == "gemini":
        await run_in_threadpool(enforce_gemini_rate_limit, limiter)

    try:
        response = await provider.generate_campaign(request)
        return response
    except APIError as exc:
        logger.warning("Gemini API generation returned HTTP %s", exc.code)
        if exc.code == 429:
            response = getattr(exc, "response", None)
            retry_after = response.headers.get("Retry-After", "") if response is not None else ""
            headers = {"Retry-After": retry_after} if retry_after.isascii() and retry_after.isdecimal() else None
            raise HTTPException(429, detail={"code": "gemini_quota_exhausted"}, headers=headers) from exc
        if exc.code in {408, 504}:
            raise HTTPException(504, detail={"code": "gemini_timeout"}) from exc
        if exc.code in {400, 401, 402, 403, 404}:
            raise HTTPException(503, detail={"code": "gemini_configuration"}) from exc
        raise HTTPException(503, detail={"code": "gemini_unavailable"}) from exc
    except (TimeoutException, TimeoutError) as exc:
        raise HTTPException(504, detail={"code": "gemini_timeout"}) from exc
    except (RequestError, RuntimeError) as exc:
        logger.warning("AI generation failed (%s)", type(exc).__name__)
        raise HTTPException(503, detail={"code": "gemini_unavailable"}) from exc
    except ValueError as val_err:
        logger.warning("Content generation parsing error (%s)", type(val_err).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Invalid AI generation output.",
        ) from val_err
    except Exception as exc:
        logger.error("Unexpected error during campaign generation (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected generation error.",
        ) from exc
