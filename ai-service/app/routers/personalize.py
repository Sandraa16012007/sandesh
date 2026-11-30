from fastapi import APIRouter, Depends
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from app.personalization import personalize
from app.schemas.personalization import PersonalizationRequest, PersonalizationResponse
from app.security import verify_service_token


class PersonalizationRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request):
            try:
                return await handler(request)
            except RequestValidationError:
                return JSONResponse(status_code=422, content={"detail": "Invalid personalization request."})

        return handle


router = APIRouter(prefix="/v1", tags=["Personalization"], route_class=PersonalizationRoute)


@router.post("/personalize", responses={
    401: {"description": "Invalid service token"},
    422: {"description": "Invalid personalization input"},
})
def personalize_draft(
    request: PersonalizationRequest,
    _token: str = Depends(verify_service_token),
) -> PersonalizationResponse:
    return personalize(request)
