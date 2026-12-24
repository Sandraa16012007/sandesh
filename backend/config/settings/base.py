"""
Base Django settings for SANDESH project.
"""
import json
import sys
from datetime import timedelta
from pathlib import Path

from decouple import Csv, config

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Core Security
SECRET_KEY = config(
    "DJANGO_SECRET_KEY",
    default="django-insecure-sandesh-backend-dev-secret-key-change-in-prod-50chars",
)
DEBUG = config("DJANGO_DEBUG", default=False, cast=bool)
ALLOWED_HOSTS = config(
    "DJANGO_ALLOWED_HOSTS",
    default="localhost,127.0.0.1,backend,web",
    cast=Csv(),
)

# Application definition
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
]

LOCAL_APPS = [
    "apps.core",
    "apps.accounts",
    "apps.audit_logs",
    "apps.organizations",
    "apps.masters",
    "apps.audience",
    "apps.segments",
    "apps.campaigns",
    "apps.templates",
]

AUTH_USER_MODEL = "accounts.User"

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Database (PostgreSQL 16)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": config("POSTGRES_DB", default="sandesh"),
        "USER": config("POSTGRES_USER", default="sandesh"),
        "PASSWORD": config("POSTGRES_PASSWORD", default="sandesh_dev_password"),
        "HOST": config("POSTGRES_HOST", default="db"),
        "PORT": config("POSTGRES_PORT", default="5432"),
        "CONN_MAX_AGE": config("CONN_MAX_AGE", default=60, cast=int),
    }
}

# Password validation (PRD Section 8.2 D2-05, 12.1)
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
        "OPTIONS": {
            "user_attributes": ("email", "full_name"),
            "max_similarity": 0.7,
        },
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {
            "min_length": 10,
        },
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# Password reset & invitation timeouts (PRD Section 12.1)
PASSWORD_RESET_TIMEOUT = 24 * 60 * 60  # 1 day (86,400s)
INVITATION_TIMEOUT = 3 * 24 * 60 * 60  # 3 days (259,200s)

# Internationalization
LANGUAGE_CODE = "en-us"
TIME_ZONE = config("DJANGO_TIME_ZONE", default="Asia/Kolkata")
USE_I18N = True
USE_TZ = True

# The audience API is mounted at `api/v1/audience` without a trailing slash
# (PRD 10.1), so its sub-routes start with `/`. That is intentional and
# resolving/reversing correctly, but Django's style check W002 would otherwise
# flag every audience sub-route on every manage.py command.
SILENCED_SYSTEM_CHECKS = ["urls.W002"]

# Static files (CSS, JavaScript, Images)
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Frontend App URL
FRONTEND_URL = config(
    "FRONTEND_URL",
    default=config("FRONTEND_BASE_URL", default="http://localhost:3000"),
)

# Redis & Celery
REDIS_URL = config("REDIS_URL", default="redis://redis:6379/0")
CELERY_BROKER_URL = config("CELERY_BROKER_URL", default="redis://redis:6379/1")
CELERY_RESULT_BACKEND = config("CELERY_RESULT_BACKEND", default="redis://redis:6379/2")
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60

# CSV audience import (PRD Sections 8.3 and 13.5)
IMPORT_EXECUTION_MODE = config("IMPORT_EXECUTION_MODE", default="celery")
IMPORT_SYNC_FALLBACK = config("IMPORT_SYNC_FALLBACK", default=True, cast=bool)
IMPORT_MAX_ROWS = config("IMPORT_MAX_ROWS", default=10000, cast=int)
IMPORT_MAX_FILE_MB = config("IMPORT_MAX_FILE_MB", default=5, cast=int)
IMPORT_CHUNK_SIZE = config("IMPORT_CHUNK_SIZE", default=500, cast=int)

# Email (Mailpit in dev)
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = config("EMAIL_HOST", default="mailpit")
EMAIL_PORT = config("EMAIL_PORT", default=1025, cast=int)
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = config("EMAIL_USE_TLS", default=False, cast=bool)
DEFAULT_FROM_EMAIL = config(
    "DEFAULT_FROM_EMAIL",
    default="SANDESH <no-reply@sandesh.local>",
)

# Campaign provider smoke tests. Account mail keeps its own settings above.
CAMPAIGN_EMAIL_PROVIDER = config("CAMPAIGN_EMAIL_PROVIDER", default="mailpit")
CAMPAIGN_MAILPIT_SENDER_EMAIL = config("CAMPAIGN_MAILPIT_SENDER_EMAIL", default="campaigns@sandesh.com")
CAMPAIGN_SMS_PROVIDER = config("CAMPAIGN_SMS_PROVIDER", default="mock")
CAMPAIGN_BREVO_API_KEY = config("CAMPAIGN_BREVO_API_KEY", default="")
CAMPAIGN_BREVO_SENDER_EMAIL = config("CAMPAIGN_BREVO_SENDER_EMAIL", default="")
CAMPAIGN_TEXTBEE_API_KEY = config("CAMPAIGN_TEXTBEE_API_KEY", default="")
CAMPAIGN_TEXTBEE_DEVICE_ID = config("CAMPAIGN_TEXTBEE_DEVICE_ID", default="")
CAMPAIGN_GMAIL_ADDRESS = config("CAMPAIGN_GMAIL_ADDRESS", default="")
CAMPAIGN_GMAIL_APP_PASSWORD = config("CAMPAIGN_GMAIL_APP_PASSWORD", default="")
CAMPAIGN_EMAIL_LIVE_ALLOWLIST = config("CAMPAIGN_EMAIL_LIVE_ALLOWLIST", default="", cast=Csv())
CAMPAIGN_SMS_LIVE_ALLOWLIST = config("CAMPAIGN_SMS_LIVE_ALLOWLIST", default="", cast=Csv())
CAMPAIGN_EMAIL_LIVE_DAILY_CAP = config("CAMPAIGN_EMAIL_LIVE_DAILY_CAP", default=1, cast=int)
CAMPAIGN_SMS_LIVE_DAILY_CAP = config("CAMPAIGN_SMS_LIVE_DAILY_CAP", default=1, cast=int)
CAMPAIGN_PUBLIC_BASE_URL = config("CAMPAIGN_PUBLIC_BASE_URL", default="https://campaigns.example.invalid")
CAMPAIGN_ENGAGEMENT_ENABLED = config("CAMPAIGN_ENGAGEMENT_ENABLED", default=False, cast=bool)
CAMPAIGN_ENGAGEMENT_FIXTURE = config("CAMPAIGN_ENGAGEMENT_FIXTURE", default=False, cast=bool)
CAMPAIGN_ENGAGEMENT_DESTINATION = config("CAMPAIGN_ENGAGEMENT_DESTINATION", default="")
CAMPAIGN_BREVO_WEBHOOK_SECRET = config("CAMPAIGN_BREVO_WEBHOOK_SECRET", default="")
CAMPAIGN_BREVO_OPEN_TRACKING = config("CAMPAIGN_BREVO_OPEN_TRACKING", default=False, cast=bool)
CAMPAIGN_ORGANIZATION_NAME = config("CAMPAIGN_ORGANIZATION_NAME", default="")
CAMPAIGN_CONTACT_INFO = config("CAMPAIGN_CONTACT_INFO", default="")

# CORS and CSRF
CORS_ALLOWED_ORIGINS = config(
    "CORS_ALLOWED_ORIGINS",
    default="http://localhost:3000,http://127.0.0.1:3000",
    cast=Csv(),
)
CSRF_TRUSTED_ORIGINS = config(
    "CSRF_TRUSTED_ORIGINS",
    default="http://localhost:3000,http://127.0.0.1:3000",
    cast=Csv(),
)
CORS_ALLOW_CREDENTIALS = True

# Data protection and privacy (PRD Appendix A5, Section 13.5)
MASK_PII_FOR_COMM_TEAM = config("MASK_PII_FOR_COMM_TEAM", default=True, cast=bool)

# Django REST Framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "apps.accounts.authentication.SANDESHJWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.exceptions.custom_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/min",
        "user": "120/min",
        "login": "5/min",
        "register": "5/hour",
        "forgot_password": "5/hour",
    },
    "NUM_PROXIES": config("NUM_PROXIES", default=1, cast=int),
}

# SimpleJWT Configuration
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "AUTH_HEADER_NAME": "HTTP_AUTHORIZATION",
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "AUTH_TOKEN_CLASSES": ("rest_framework_simplejwt.tokens.AccessToken",),
    "TOKEN_TYPE_CLAIM": "token_type",
}

# drf-spectacular
SPECTACULAR_SETTINGS = {
    "TITLE": "SANDESH API",
    "DESCRIPTION": "SANDESH - Multi-channel targeted messaging platform API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "ENUM_NAME_OVERRIDES": {
        "UserStatusEnum": "apps.accounts.models.UserStatus.choices",
        "ImportJobStatusEnum": "apps.audience.models.ImportJobStatus.choices",
        "QualityFindingStatusEnum": ["PASS", "WARNING", "BLOCKED"],
    },
}

# ------------------------------------------------------------------------------
# AI Service Integration (Milestone 2)
# ------------------------------------------------------------------------------
AI_SERVICE_URL = config("AI_SERVICE_URL", default="http://ai-service:8001")
AI_SERVICE_TOKEN = config("AI_SERVICE_TOKEN", default="sandesh-ai-service-token-dev-secret")
AI_SERVICE_TIMEOUT_SECONDS = config("AI_SERVICE_TIMEOUT_SECONDS", default=60.0, cast=float)
AI_QUALITY_POLICY = config("AI_QUALITY_POLICY", default="{}", cast=json.loads)
AI_TRANSLATION_LANGUAGE_TIMEOUT_SECONDS = min(600, max(1, config(
    "AI_TRANSLATION_LANGUAGE_TIMEOUT_SECONDS", default=300, cast=int,
)))
AI_TRANSLATION_PROVIDER = config("AI_TRANSLATION_PROVIDER", default="indictrans2")
AI_TRANSLATION_EN_INDIC_REVISION = config("AI_TRANSLATION_EN_INDIC_REVISION", default="main")
AI_TRANSLATION_INDIC_EN_REVISION = config("AI_TRANSLATION_INDIC_EN_REVISION", default="main")
AI_SENTIMENT_USE_MODEL = config("AI_SENTIMENT_USE_MODEL", default=True, cast=bool)

CELERY_TASK_ROUTES = {
    "campaigns.translate_job_step": {"queue": "translation"},
    "campaigns.dispatch_due_runs": {"queue": "celery"},
}
CELERY_BEAT_SCHEDULE = {
    "dispatch-campaign-runs": {
        "task": "campaigns.dispatch_due_runs",
        "schedule": 5.0,
        "options": {"expires": 12},
    },
    "dispatch-translation-step": {
        "task": "campaigns.dispatch_translation_step",
        "schedule": 5.0,
        "options": {"expires": 10},
    },
}

