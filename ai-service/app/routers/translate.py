from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from starlette.concurrency import run_in_threadpool

from app.config import Settings, get_settings
from app.schemas.translation import TranslationRequest, TranslationResponse
from app.security import verify_service_token
from app.translation import ModelUnavailable, get_translator


class TranslationRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request):
            try:
                return await handler(request)
            except RequestValidationError as exc:
                # Never echo campaign copy or malformed Unicode in errors.
                return JSONResponse(status_code=422, content={
                    "detail": "Invalid translation request.",
                    "code": "invalid_translation_input",
                    "errors": sorted({str(error["loc"][1]) if len(error["loc"]) > 1
                                      else "body" for error in exc.errors()} & {
                                          "source_language", "target_languages", "texts",
                                          "time_budget_seconds", "model_revision",
                                      }),
                })

        return handle


router = APIRouter(prefix="/v1", tags=["Translation"], route_class=TranslationRoute)


def configured_adapter(settings):
    return get_translator(
        settings.AI_TRANSLATION_PROVIDER, settings.AI_TRANSLATION_CONCURRENCY,
        settings.AI_TRANSLATION_EN_INDIC_REVISION, settings.AI_TRANSLATION_INDIC_EN_REVISION,
    )


@router.get("/translation-profile")
async def translation_profile(
    _token: str = Depends(verify_service_token),
    settings: Settings = Depends(get_settings),
):
    if settings.AI_TRANSLATION_PROVIDER == "mock":
        return {"provider": "mock", "revision": "1"}
    provider = configured_adapter(settings).provider
    try:
        revision = await run_in_threadpool(provider.english_revision)
    except ModelUnavailable as exc:
        raise HTTPException(503, detail={"code": "model_unavailable"}) from exc
    return {"provider": "indictrans2", "revision": revision}


@router.post("/translate", response_model=TranslationResponse, responses={
    401: {"description": "Invalid service token"},
    422: {"description": "Invalid translation input"},
    503: {"description": "Translation capacity exhausted"},
})
async def translate(
    request: TranslationRequest,
    _token: str = Depends(verify_service_token),
    settings: Settings = Depends(get_settings),
):
    adapter = configured_adapter(settings)
    response = await run_in_threadpool(adapter.try_translate, request)
    if response is None:
        raise HTTPException(503, detail={"code": "translation_busy"}, headers={"Retry-After": "5"})
    return response
