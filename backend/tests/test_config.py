"""Configuration and safety rules."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_database_treated_as_unconfigured_when_absent():
    s = Settings(DATABASE_URL=None, _env_file=None)
    assert s.database_configured is False
    assert s.database_url_safe is None


def test_password_is_masked_in_safe_url():
    s = Settings(
        DATABASE_URL="postgresql+psycopg://trader:secret123@localhost:5432/swingpilot",
        _env_file=None,
    )
    assert "secret123" not in (s.database_url_safe or "")
    assert "trader:***@localhost:5432/swingpilot" in (s.database_url_safe or "")


def test_cors_origins_parsed_into_list():
    s = Settings(CORS_ORIGINS="http://a.test, http://b.test", _env_file=None)
    assert s.cors_origins == ["http://a.test", "http://b.test"]


def test_invalid_environment_rejected():
    with pytest.raises(ValidationError):
        Settings(APP_ENV="prod", _env_file=None)


def test_unsafe_risk_percentage_rejected():
    with pytest.raises(ValidationError):
        Settings(DEFAULT_RISK_PER_TRADE_PCT=50, _env_file=None)
