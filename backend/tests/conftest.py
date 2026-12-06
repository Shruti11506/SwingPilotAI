"""Test fixtures.

The suite is hermetic on purpose: environment variables are set here so a local
backend/.env (which may well point at a real database) cannot change the
outcome. Environment variables take precedence over the .env file in
pydantic-settings, so these win.
"""

import os

os.environ["APP_ENV"] = "test"
os.environ["APP_NAME"] = "SwingPilot AI"
os.environ["APP_TAGLINE"] = "Scan smarter. Validate setups. Control risk."
# Empty (not absent) so a DATABASE_URL in .env cannot leak into the tests.
os.environ["DATABASE_URL"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(scope="session")
def settings():
    get_settings.cache_clear()
    return get_settings()


@pytest.fixture(scope="session")
def client():
    with TestClient(create_app()) as c:
        yield c


@pytest.fixture(autouse=True)
def _clear_market_cache():
    """Market data is cached in-process; tests must not inherit each other's."""
    from app.data.cache import market_cache

    market_cache.clear()
    yield
    market_cache.clear()
