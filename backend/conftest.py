"""Keep shared API throttle counters independent across tests."""
import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def clear_test_cache():
    cache.clear()
