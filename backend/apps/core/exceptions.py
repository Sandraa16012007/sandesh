"""
Custom exception handler ensuring standard SANDESH error envelope:
{
    "error": {
        "code": "validation_error",
        "message": "One or more fields are invalid.",
        "details": { ... }
    }
}
"""
import logging
from typing import Any, Dict
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)

CODE_MAP = {
    status.HTTP_400_BAD_REQUEST: "validation_error",
    status.HTTP_401_UNAUTHORIZED: "not_authenticated",
    status.HTTP_403_FORBIDDEN: "permission_denied",
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_405_METHOD_NOT_ALLOWED: "method_not_allowed",
    status.HTTP_409_CONFLICT: "conflict",
    status.HTTP_429_TOO_MANY_REQUESTS: "throttled",
    status.HTTP_500_INTERNAL_SERVER_ERROR: "server_error",
}


def custom_exception_handler(exc: Exception, context: Dict[str, Any]) -> Response:
    """Standardize error envelopes across the entire API."""
    response = exception_handler(exc, context)

    if response is None:
        logger.exception("Unhandled server exception: %s", exc)
        return Response(
            {
                "error": {
                    "code": "server_error",
                    "message": "An unexpected server error occurred.",
                    "details": {},
                }
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    code = CODE_MAP.get(response.status_code, "error")
    message = "An error occurred."
    details: Dict[str, Any] = {}

    data = response.data
    if isinstance(data, dict):
        if "detail" in data:
            message = str(data["detail"])
            if hasattr(data["detail"], "code") and data["detail"].code:
                code = str(data["detail"].code)
            extra_details = {k: v for k, v in data.items() if k != "detail"}
            if extra_details:
                details = extra_details
        elif "error" in data and isinstance(data["error"], dict):
            # Already formatted
            return response
        else:
            message = "One or more fields are invalid."
            details = data
    elif isinstance(data, list):
        message = "Validation error."
        details = {"non_field_errors": data}
    else:
        message = str(data)

    response.data = {
        "error": {
            "code": code,
            "message": message,
            "details": details,
        }
    }
    return response

