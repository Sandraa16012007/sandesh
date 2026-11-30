"""
SANDESH AI Service - FastAPI application entrypoint.
Milestone 2, Day 1: AI Infrastructure.
"""
from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.limiter import get_rate_limiter
from app.routers.generate import router as generate_router
from app.routers.health import router as health_router
from app.routers.personalize import router as personalize_router
from app.routers.tone import router as tone_router
from app.routers.translate import router as translate_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("sandesh-ai-service")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown hooks."""
    settings = get_settings()
    logger.info("Starting %s in %s environment", settings.AI_SERVICE_NAME, settings.APP_ENV)
    logger.info("Active provider: %s, Model: %s", settings.AI_PROVIDER, settings.GEMINI_MODEL)
    limiter = get_rate_limiter()
    redis_connected = limiter.ping_redis()
    logger.info("Redis rate-limiter connected: %s", redis_connected)
    yield
    logger.info("Shutting down %s", settings.AI_SERVICE_NAME)


app = FastAPI(
    title="SANDESH AI Service",
    description=(
        "FastAPI AI Content Generation and Multilingual Communication Engine for SANDESH.\n\n"
        "Provides structured campaign message creation, channel-tailored variants, "
        "sentiment-aware adaptation, and multilingual translation for Indian languages.\n\n"
        "Features atomic Redis-backed rate limiting (2 Gemini API attempts / rolling 60s) "
        "and internal service-token authentication."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Routers
app.include_router(health_router)
app.include_router(generate_router)
app.include_router(translate_router)
app.include_router(personalize_router)
app.include_router(tone_router)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Unified RFC 7807 compliant exception handler for unexpected errors."""
    logger.exception("Unhandled error processing request: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "type": "https://sandesh.gov.in/errors/internal-server-error",
            "title": "Internal Server Error",
            "status": 500,
            "detail": "An unexpected error occurred while processing the request.",
            "instance": request.url.path,
        },
    )
