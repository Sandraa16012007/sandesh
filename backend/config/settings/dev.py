"""
Development settings for SANDESH project.
"""
from .base import *  # noqa: F401, F403
from decouple import config

DEBUG = config("DJANGO_DEBUG", default=True, cast=bool)

# Show browsable API renderer in development
REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = (  # noqa: F405
    "rest_framework.renderers.JSONRenderer",
    "rest_framework.renderers.BrowsableAPIRenderer",
)

# In dev, allow django internal IPs if debug toolbar or dev tools are added
INTERNAL_IPS = [
    "127.0.0.1",
    "localhost",
]

