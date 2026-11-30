"""
Production settings for SANDESH project.
"""
from .base import *  # noqa: F401, F403
from decouple import config
from django.core.exceptions import ImproperlyConfigured

DEBUG = False

SECRET_KEY = config("DJANGO_SECRET_KEY")
AI_SERVICE_TOKEN = config("AI_SERVICE_TOKEN")
if len(AI_SERVICE_TOKEN) < 32 or AI_SERVICE_TOKEN == "sandesh-ai-service-token-dev-secret":
    raise ImproperlyConfigured("Set a dedicated AI_SERVICE_TOKEN of at least 32 characters in production.")

# Strict security settings
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = (  # noqa: F405
    "rest_framework.renderers.JSONRenderer",
)

