"""
Internal service-token authentication for SANDESH AI service.
Secures inter-service calls from Django backend / Celery workers.
"""
import secrets
from typing import Optional
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPBearer, HTTPAuthorizationCredentials

from app.config import Settings, get_settings

# Support both X-Service-Token header and Bearer token for inter-service communication
api_key_header = APIKeyHeader(name="X-Service-Token", auto_error=False)
bearer_auth = HTTPBearer(auto_error=False)


async def verify_service_token(
    header_token: Optional[str] = Security(api_key_header),
    bearer_creds: Optional[HTTPAuthorizationCredentials] = Security(bearer_auth),
    settings: Settings = Depends(get_settings),
) -> str:
    """
    Validate that incoming request contains a valid internal service token.
    Accepts token via either 'X-Service-Token' header or 'Authorization: Bearer <token>'.
    Raises 401 Unauthorized if missing or invalid.
    """
    expected_token = settings.AI_SERVICE_TOKEN

    provided_token: Optional[str] = None
    if header_token:
        provided_token = header_token
    elif bearer_creds and bearer_creds.credentials:
        provided_token = bearer_creds.credentials

    if not provided_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing service authentication token. Provide X-Service-Token or Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Constant-time comparison to prevent timing attacks
    if not secrets.compare_digest(provided_token.encode("utf-8"), expected_token.encode("utf-8")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid service authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return provided_token
