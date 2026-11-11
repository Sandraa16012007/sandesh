"""
Test settings for SANDESH.
Overrides dev settings to use a local SQLite database so the backend test suite
can run without Docker or PostgreSQL. Additive only: dev/prod settings are
unchanged.
"""
from .dev import *  # noqa: F401, F403

# SQLite for fast, dependency-free test runs (file-based so the test runner
# and all test connections share the same database)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "test_db.sqlite3",
    }
}

# Speed up password hashing in tests
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

# Test email backend: capture in memory
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Keep CORS permissive for the local test client
CORS_ALLOW_ALL_ORIGINS = True
