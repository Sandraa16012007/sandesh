from typing import Annotated

from fastapi import APIRouter, Depends, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from app.config import Settings, get_settings
from app.quality import screen_copy
from app.schemas.quality import QualityReport, QualityRequest
from app.security import verify_service_token


class QualityRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request):
            try:
                return await handler(request)
            except RequestValidationError:
                return JSONResponse(
                    status_code=422, content={"detail": "Invalid quality-check input."},
                    headers={"Cache-Control": "no-store"},
                )

        return handle


router = APIRouter(prefix="/v1", tags=["Quality and compliance"], route_class=QualityRoute,
                   dependencies=[Depends(verify_service_token)])


@router.post("/quality-check", responses={422: {"description": "Invalid quality-check input"}})
def quality_check(
    request: QualityRequest, response: Response, settings: Annotated[Settings, Depends(get_settings)],
) -> QualityReport:
    response.headers["Cache-Control"] = "no-store"
    return screen_copy(request, settings.AI_QUALITY_POLICY)
