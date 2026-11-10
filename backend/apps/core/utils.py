"""
Core utilities for SANDESH platform.
Implements client IP extraction respecting DRF NUM_PROXIES (PRD Section 12.1).
"""
from typing import Optional
from django.http import HttpRequest
from rest_framework.request import Request
from rest_framework.settings import api_settings


def get_client_ip(request: HttpRequest | Request) -> str:
    """
    Extract the real client IP address from request headers.
    Correctly handles reverse proxies (e.g., Next.js rewrite / reverse proxy)
    by parsing X-Forwarded-For according to DRF's NUM_PROXIES setting.
    """
    meta = getattr(request, "_request", request).META
    xff = meta.get("HTTP_X_FORWARDED_FOR")
    remote_addr = meta.get("REMOTE_ADDR") or ""

    num_proxies: Optional[int] = getattr(api_settings, "NUM_PROXIES", 1)

    if num_proxies is not None and num_proxies > 0 and xff:
        addrs = [a.strip() for a in xff.split(",") if a.strip()]
        if addrs:
            return addrs[-min(num_proxies, len(addrs))]

    return remote_addr

