"""Application metadata: identity, configuration and roadmap status."""

from fastapi import APIRouter

from app.core.config import settings
from app.core.phases import PHASES
from app.schemas.health import AppMeta, PhaseInfo

router = APIRouter(tags=["meta"])


@router.get("/meta", response_model=AppMeta, summary="Application metadata")
def meta() -> AppMeta:
    return AppMeta(
        name=settings.APP_NAME,
        tagline=settings.APP_TAGLINE,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        api_prefix=settings.API_V1_PREFIX,
        default_holding_period_days=settings.DEFAULT_HOLDING_PERIOD_DAYS,
        default_risk_per_trade_pct=settings.DEFAULT_RISK_PER_TRADE_PCT,
        phases=[PhaseInfo(**phase) for phase in PHASES],
    )
