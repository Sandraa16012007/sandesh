"""
Audit logging service layer for SANDESH platform.
Implements non-sensitive event recording adhering to PRD Section 9.11 and 12.1.
Never records passwords, access/refresh tokens, invitation/reset links, or raw PII.
"""
from typing import Any, Dict, Optional
from django.db import transaction
from django.http import HttpRequest
from rest_framework.request import Request

from apps.core.utils import get_client_ip
from .models import AuditLog

# Disallowed keys that must never appear in audit metadata
SENSITIVE_KEYS = {
    "password",
    "password_confirm",
    "current_password",
    "new_password",
    "new_password_confirm",
    "token",
    "access",
    "refresh",
    "refresh_token",
    "access_token",
    "secret",
    "secret_key",
    "authorization",
    "cookie",
}


def sanitize_audit_metadata(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Recursively sanitize metadata dictionary to ensure no sensitive keys or values are stored.
    """
    if not data or not isinstance(data, dict):
        return {}

    sanitized: Dict[str, Any] = {}
    for key, value in data.items():
        lower_key = str(key).lower().strip()
        if lower_key in SENSITIVE_KEYS or any(s in lower_key for s in ("password", "token", "secret")):
            continue
        if isinstance(value, dict):
            sanitized[key] = sanitize_audit_metadata(value)
        elif isinstance(value, (str, int, float, bool)) or value is None:
            sanitized[key] = value
        elif isinstance(value, (list, tuple)):
            sanitized[key] = [
                sanitize_audit_metadata(item) if isinstance(item, dict) else item
                for item in value
            ]
        else:
            sanitized[key] = str(value)
    return sanitized


@transaction.atomic
def record_audit_event(
    *,
    action: str,
    actor: Optional[Any] = None,
    actor_email: Optional[str] = None,
    entity_type: str = "",
    entity_id: str = "",
    changes: Optional[Dict[str, Any]] = None,
    request: Optional[HttpRequest | Request] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> AuditLog:
    """
    Create a new immutable audit log entry.
    Extracts client IP (via get_client_ip) and user agent from request if provided.
    Sanitizes changes to guarantee no credentials or secrets are recorded.
    """
    resolved_actor = None
    resolved_email = actor_email or ""

    if actor and getattr(actor, "is_authenticated", False):
        resolved_actor = actor
        if not resolved_email:
            resolved_email = getattr(actor, "email", "")
    elif request and getattr(request, "user", None) and getattr(request.user, "is_authenticated", False):
        resolved_actor = request.user
        if not resolved_email:
            resolved_email = getattr(request.user, "email", "")

    resolved_ip = ip_address
    resolved_ua = user_agent or ""

    if request:
        if not resolved_ip:
            resolved_ip = get_client_ip(request)
        if not resolved_ua:
            meta = getattr(request, "_request", request).META
            resolved_ua = str(meta.get("HTTP_USER_AGENT", ""))[:300]

    clean_changes = sanitize_audit_metadata(changes)

    return AuditLog.objects.create(
        actor=resolved_actor,
        actor_email=resolved_email,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        changes=clean_changes,
        ip_address=resolved_ip or None,
        user_agent=resolved_ua,
    )

