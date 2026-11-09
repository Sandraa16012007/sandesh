"""
Pytest configuration and fixtures for accounts tests.
"""
import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def reset_cache_and_throttles():
    """
    Clear Django cache before and after every test to ensure fresh rate throttle buckets.
    """
    cache.clear()
    yield
    cache.clear()

