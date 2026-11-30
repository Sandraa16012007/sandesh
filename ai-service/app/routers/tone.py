from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from app.config import Settings, get_settings
from app.limiter import RateLimiter, enforce_gemini_rate_limit, get_rate_limiter
from app.providers.gemini_provider import GeminiProvider
from app.schemas.tone import (
    AnalysisReport,
    AnalysisRequest,
    OptimizeRequest,
    OptimizeResponse,
)
from app.security import verify_service_token
from app.sentiment import analyze_sentiment
from app.tone import STYLE_RULES, apply_rules, assess_tone, eligible_rules, suggest


class ToneRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request):
            try:
                return await handler(request)
            except RequestValidationError:
                return JSONResponse(status_code=422, content={"detail": "Invalid copy or analysis options."})

        return handle


router = APIRouter(prefix="/v1", tags=["Sentiment and tone"], route_class=ToneRoute,
                   dependencies=[Depends(verify_service_token)])


@router.post("/sentiment", responses={422: {"description": "Invalid copy or analysis options"}})
def sentiment(request: AnalysisRequest, settings: Annotated[Settings, Depends(get_settings)]) -> AnalysisReport:
    tone, counts = assess_tone(request.draft_copy, request.language, request.category)
    return AnalysisReport(
        language=request.language,
        sentiment=analyze_sentiment(request.draft_copy, request.language, settings),
        tone=tone,
        suggestions=suggest(request.draft_copy, request.language, request.category, counts),
        limitations=[
            "The report covers the primary subject and body, using language-specific word and sentence cues for tone.",
            "These are writing signals only. A person must verify accuracy, suitability and compliance.",
        ],
    )


@router.post("/optimize", responses={
    422: {"description": "Invalid copy or optimization options"},
    429: {"description": "Shared Gemini quota exhausted"},
    503: {"description": "Explicit Gemini optimization unavailable"},
})
def optimize(
    request: OptimizeRequest, settings: Annotated[Settings, Depends(get_settings)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> OptimizeResponse:
    rules = eligible_rules(request.draft_copy, request.language, request.category)
    model = "sandesh-tone-rules-v1"
    if request.method == "gemini" and rules:
        if not settings.is_gemini_active:
            raise HTTPException(503, detail="Gemini optimization is unavailable.")
        enforce_gemini_rate_limit(limiter)
        provider = GeminiProvider(settings.GEMINI_API_KEY, settings.GEMINI_MODEL)
        try:
            rules = provider.choose_style_rules(request.category, request.language, {code: STYLE_RULES[code] for code in rules})
        except ValueError as exc:
            raise HTTPException(502, detail="Gemini returned invalid style edits.") from exc
        except Exception as exc:
            raise HTTPException(503, detail="Gemini optimization failed.") from exc
        model = provider.model_name

    copy = apply_rules(request.draft_copy, rules)
    before, _ = assess_tone(request.draft_copy, request.language, request.category)
    after, _ = assess_tone(copy, request.language, request.category)
    return OptimizeResponse(method=request.method, model=model, copy=copy, applied_rules=rules,
                            before_tone=before, after_tone=after)
