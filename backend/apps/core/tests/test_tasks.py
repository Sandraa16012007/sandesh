"""
Tests for Celery task and custom exception handling.
"""
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from apps.core.exceptions import custom_exception_handler
from apps.core.tasks import test_celery_task


def test_celery_test_task_execution():
    """Verify Celery task executes and returns expected sum."""
    res = test_celery_task.apply(args=[10, 15]).get()
    assert res["status"] == "SUCCESS"
    assert res["result"] == 25
    assert res["x"] == 10
    assert res["y"] == 15


def test_custom_exception_handler_validation_error():
    """Ensure validation errors conform to standard envelope."""
    exc = ValidationError({"email": ["Invalid format."]})
    response = custom_exception_handler(exc, {})
    assert isinstance(response, Response)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    data = response.data
    assert "error" in data
    assert data["error"]["code"] == "validation_error"
    assert "email" in data["error"]["details"]


def test_custom_exception_handler_permission_denied():
    """Ensure permission denied errors conform to standard envelope."""
    exc = PermissionDenied("Access restricted.")
    response = custom_exception_handler(exc, {})
    assert response.status_code == status.HTTP_403_FORBIDDEN
    data = response.data
    assert data["error"]["code"] == "permission_denied"
    assert data["error"]["message"] == "Access restricted."

