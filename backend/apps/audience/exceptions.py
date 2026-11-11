"""Domain exceptions for the audience module."""
from rest_framework.exceptions import APIException


class DuplicateContactError(APIException):
    """
    Raised when a create/update would collide with an existing audience member.

    Uses the standard SANDESH error envelope with the machine-readable code
    ``duplicate`` and a field-specific message so forms can highlight the
    conflicting input (PRD Sections 8.3 D3-06 and 10.1).
    """

    status_code = 400
    default_code = "duplicate"

    def __init__(self, field: str, message: str):
        self.field = field
        detail = {
            "error": {
                "code": "duplicate",
                "message": message,
                "details": {field: [message]},
            }
        }
        super().__init__(detail)


class InvalidImportFile(APIException):
    """
    File-level CSV rejection (PRD Section 8.3).

    Returned with HTTP 400 and ``error.code = "invalid_file"`` before any job
    is created. ``details`` holds one or more human-readable reasons.
    """

    status_code = 400
    default_code = "invalid_file"

    def __init__(self, message: str, details: dict | None = None):
        detail = {
            "error": {
                "code": "invalid_file",
                "message": message,
                "details": details or {},
            }
        }
        super().__init__(detail)

