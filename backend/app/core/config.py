"""Application configuration.

All runtime configuration is read from environment variables (or a local .env
file).  Nothing secret is ever hardcoded here -- see .env.example for the list
of keys the application understands.
"""

import os
from functools import lru_cache
from typing import List, Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Identity -----------------------------------------------------------
    APP_NAME: str = "SwingPilot AI"
    APP_TAGLINE: str = "Scan smarter. Validate setups. Control risk."
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # --- API ----------------------------------------------------------------
    API_V1_PREFIX: str = "/api/v1"
    BACKEND_HOST: str = "127.0.0.1"
    BACKEND_PORT: int = 8000

    # Comma separated list of allowed browser origins.
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # --- Database -----------------------------------------------------------
    # Left unset on purpose: the app must start and report honestly that the
    # database is not configured rather than crash or pretend to be healthy.
    DATABASE_URL: Optional[str] = None
    DB_CONNECT_TIMEOUT: int = 5
    DB_ECHO: bool = False

    # --- Auth (Phase 12) ----------------------------------------------------
    # SECRET_KEY signs JWT tokens. Must be overridden in production via env var.
    # Generate a strong key with: python -c "import secrets; print(secrets.token_hex(32))"
    SECRET_KEY: str = "change-me-in-production-use-a-long-random-string"
    JWT_ACCESS_TOKEN_EXPIRE_HOURS: int = 72

    # --- Research data providers (Phase 5) ----------------------------------
    #: Comma-separated RSS/Atom feed URLs for company news. EMPTY BY DESIGN:
    #: which feeds may be consumed is the operator's decision, so SwingPilot
    #: ships none and the RSS provider stays inert until this is set.
    NEWS_RSS_FEEDS: str = ""
    NEWS_HTTP_TIMEOUT: float = 8.0
    NEWS_MAX_ARTICLES: int = 25
    NEWS_LOOKBACK_DAYS: int = 45
    FUNDAMENTALS_CACHE_TTL: int = 21600   # 6h: statements change quarterly, not hourly
    NEWS_CACHE_TTL: int = 900             # 15m
    EVENTS_CACHE_TTL: int = 3600          # 1h
    PROVIDER_RETRIES: int = 1

    # --- Optional AI interpretation (Phase 5, step 11) ----------------------
    #: Interpretation is OFF unless both of these are set. No key is bundled and
    #: none is requested at runtime: enabling a model costs money, which needs
    #: the operator's explicit decision. With it off, every explanation comes
    #: from the deterministic narrative generator instead - never from nothing,
    #: and never from a model guessing numbers.
    AI_INTERPRETATION_ENABLED: bool = False
    AI_PROVIDER: str = "anthropic"
    AI_MODEL: str = ""
    AI_API_KEY: Optional[str] = None
    AI_TIMEOUT: float = 30.0
    AI_MAX_OUTPUT_TOKENS: int = 900

    # --- Trading defaults (configurable, used from Phase 7 onwards) ---------
    DEFAULT_HOLDING_PERIOD_DAYS: int = 10
    DEFAULT_RISK_PER_TRADE_PCT: float = 1.0

    @field_validator("APP_ENV")
    @classmethod
    def _validate_env(cls, v: str) -> str:
        allowed = {"development", "test", "staging", "production"}
        if v not in allowed:
            raise ValueError(f"APP_ENV must be one of {sorted(allowed)}, got {v!r}")
        return v

    @field_validator("AI_PROVIDER")
    @classmethod
    def _validate_ai_provider(cls, v: str) -> str:
        allowed = {"anthropic", "openai", "none"}
        if v not in allowed:
            raise ValueError(f"AI_PROVIDER must be one of {sorted(allowed)}, got {v!r}")
        return v

    @field_validator("DATABASE_URL")
    @classmethod
    def _normalize_database_url(cls, v: Optional[str]) -> Optional[str]:
        if not v:
            return v
        url = v.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @field_validator("DEFAULT_RISK_PER_TRADE_PCT")
    @classmethod
    def _validate_risk(cls, v: float) -> float:
        if not 0 < v <= 10:
            raise ValueError("DEFAULT_RISK_PER_TRADE_PCT must be between 0 and 10")
        return v

    @property
    def cors_origins(self) -> List[str]:
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        for env_key in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
            host = os.environ.get(env_key, "").strip()
            if host:
                origin = host if host.startswith("http") else f"https://{host}"
                if origin not in origins:
                    origins.append(origin)
        return origins

    @property
    def news_rss_feeds(self) -> List[str]:
        return [f.strip() for f in self.NEWS_RSS_FEEDS.split(",") if f.strip()]

    @property
    def ai_configured(self) -> bool:
        """True only when a model AND a key are present. Enabling without a key
        would mean silently falling back, which is the behaviour this avoids."""
        return bool(
            self.AI_INTERPRETATION_ENABLED
            and self.AI_API_KEY
            and self.AI_API_KEY.strip()
            and self.AI_MODEL
            and self.AI_MODEL.strip()
        )

    @property
    def ai_status_note(self) -> str:
        if self.ai_configured:
            return f"AI interpretation enabled via {self.AI_PROVIDER} ({self.AI_MODEL})."
        if self.AI_INTERPRETATION_ENABLED:
            missing = [
                name
                for name, value in (("AI_MODEL", self.AI_MODEL), ("AI_API_KEY", self.AI_API_KEY))
                if not (value or "").strip()
            ]
            return (
                "AI interpretation is switched on but not usable: "
                f"{', '.join(missing)} not set. Deterministic explanations are used."
            )
        return (
            "AI interpretation is off. Explanations are generated deterministically from "
            "the retrieved figures. No model is called and nothing is billed."
        )

    @property
    def database_configured(self) -> bool:
        return bool(self.DATABASE_URL and self.DATABASE_URL.strip())

    @property
    def database_url_safe(self) -> Optional[str]:
        """The database URL with any password removed, safe to log or return."""
        if not self.database_configured:
            return None
        url = self.DATABASE_URL or ""
        if "@" in url and "//" in url:
            scheme, _, rest = url.partition("//")
            creds, _, host = rest.rpartition("@")
            if creds:
                user = creds.split(":", 1)[0]
                return f"{scheme}//{user}:***@{host}"
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
