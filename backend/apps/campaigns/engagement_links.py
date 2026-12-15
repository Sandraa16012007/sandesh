"""Campaign links are bearer credentials. The URL fragment stays client-side."""

import hashlib
import secrets
from datetime import timedelta
from urllib.parse import urlsplit

from django.conf import settings

from .engagement_models import EngagementLink

LINK_TTL = timedelta(days=7)
TOKEN_LENGTH = 24
TRACKED_CHANNELS = {"EMAIL", "SMS"}


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def approved_url(value, *, localhost=False):
    try:
        url = urlsplit(value)
        # Browser URL parsing treats backslashes as slashes in HTTP(S) URLs.
        if "\\" in value or any(char.isspace() for char in value) or url.username or url.password:
            return ""
        if url.hostname and (url.scheme == "https" or (
            localhost and url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1"}
        )):
            return value
    except ValueError:
        pass
    return ""


def tracking_url(channel, token):
    if not settings.CAMPAIGN_ENGAGEMENT_ENABLED or channel not in TRACKED_CHANNELS:
        return ""
    base = approved_url(settings.CAMPAIGN_PUBLIC_BASE_URL, localhost=True)
    if not base:
        return ""
    url = urlsplit(base)
    if url.query or url.fragment or url.hostname.endswith(".invalid"):
        return ""
    return f"{base.rstrip('/')}/engage#{token}"


def issue_link(attempt, channel, now):
    token = secrets.token_urlsafe(18)
    url = tracking_url(channel, token)
    if url:
        EngagementLink.objects.create(
            attempt=attempt, digest=digest(token), expires_at=now + LINK_TTL,
            destination=approved_url(settings.CAMPAIGN_ENGAGEMENT_DESTINATION,
                                     localhost=settings.CAMPAIGN_ENGAGEMENT_FIXTURE),
        )
    return url
