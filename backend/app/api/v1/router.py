from fastapi import APIRouter

from app.api.v1.endpoints import agent as agent_ep
from app.api.v1.endpoints import auth as auth_ep
from app.api.v1.endpoints import (
    decision,
    fundamentals,
    health,
    market,
    meta,
    news,
    portfolio,
    research,
    risk,
    scanner,
    strategy_lab,
    technical,
    universe,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(meta.router)
api_router.include_router(market.router)
api_router.include_router(universe.router)
api_router.include_router(scanner.router)
api_router.include_router(technical.router)
api_router.include_router(fundamentals.router)
api_router.include_router(news.router)
api_router.include_router(research.router)
api_router.include_router(decision.router)
api_router.include_router(risk.router)
api_router.include_router(portfolio.router)
api_router.include_router(strategy_lab.router)
from app.api.v1.endpoints import journal as journal_ep
api_router.include_router(journal_ep.router)
api_router.include_router(agent_ep.router, prefix="/agent", tags=["agent"])
api_router.include_router(auth_ep.router, prefix="/auth", tags=["auth"])
