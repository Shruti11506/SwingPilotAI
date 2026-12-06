"""
Phase 9 — Strategy Service Tests
Tests for CRUD operations on strategies and templates.
Uses in-memory SQLite via AsyncSession for speed.
"""

from __future__ import annotations
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

# ---------------------------------------------------------------------------
# In-memory test database setup
# ---------------------------------------------------------------------------

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

@pytest.fixture(scope="session")
def engine():
    return create_async_engine(TEST_DATABASE_URL, echo=False)

@pytest_asyncio.fixture
async def db(engine):
    from app.models.base import Base
    from app.models.strategy_lab import Strategy, StrategyRule  # ensure tables exist
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        yield session
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


# ---------------------------------------------------------------------------
# Template tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_templates_returns_8():
    from app.strategy.service import list_templates
    templates = await list_templates()
    assert len(templates) == 8

@pytest.mark.asyncio
async def test_template_keys_unique():
    from app.strategy.service import list_templates
    templates = await list_templates()
    keys = [t["key"] for t in templates]
    assert len(keys) == len(set(keys))

@pytest.mark.asyncio
async def test_all_templates_have_required_fields():
    from app.strategy.service import list_templates
    for t in await list_templates():
        assert "key" in t
        assert "name" in t
        assert "description" in t


# ---------------------------------------------------------------------------
# Strategy CRUD
# ---------------------------------------------------------------------------

SAMPLE_STRATEGY = {
    "name": "Test Strategy",
    "description": "Unit test strategy",
    "direction": "long",
    "entry_logic": "AND",
    "exit_logic": "OR",
    "tags": ["test"],
    "rules": [
        {
            "rule_type": "entry",
            "seq": 0,
            "left_indicator": "rsi",
            "left_params": {"period": 14},
            "operator": "<",
            "right_type": "value",
            "right_value": 30.0,
            "right_indicator": None,
            "right_params": {},
            "label": "RSI oversold",
        }
    ],
}

@pytest.mark.asyncio
async def test_create_strategy(db):
    from app.strategy.service import create_strategy
    result = await create_strategy(db, SAMPLE_STRATEGY)
    assert result["id"] > 0
    assert result["name"] == "Test Strategy"
    assert len(result["rules"]) == 1

@pytest.mark.asyncio
async def test_get_strategy(db):
    from app.strategy.service import create_strategy, get_strategy
    created = await create_strategy(db, SAMPLE_STRATEGY)
    fetched = await get_strategy(db, created["id"])
    assert fetched["id"] == created["id"]
    assert fetched["name"] == "Test Strategy"

@pytest.mark.asyncio
async def test_list_strategies(db):
    from app.strategy.service import create_strategy, list_strategies
    await create_strategy(db, {**SAMPLE_STRATEGY, "name": "A"})
    await create_strategy(db, {**SAMPLE_STRATEGY, "name": "B"})
    result = await list_strategies(db)
    names = [s["name"] for s in result]
    assert "A" in names
    assert "B" in names

@pytest.mark.asyncio
async def test_update_strategy(db):
    from app.strategy.service import create_strategy, update_strategy, get_strategy
    created = await create_strategy(db, SAMPLE_STRATEGY)
    await update_strategy(db, created["id"], {"name": "Updated Name"})
    fetched = await get_strategy(db, created["id"])
    assert fetched["name"] == "Updated Name"

@pytest.mark.asyncio
async def test_delete_strategy_soft(db):
    from app.strategy.service import create_strategy, delete_strategy, list_strategies
    created = await create_strategy(db, SAMPLE_STRATEGY)
    ok = await delete_strategy(db, created["id"])
    assert ok is True
    # Should not appear in active list
    active = await list_strategies(db, active_only=True)
    ids = [s["id"] for s in active]
    assert created["id"] not in ids

@pytest.mark.asyncio
async def test_get_nonexistent_returns_none(db):
    from app.strategy.service import get_strategy
    result = await get_strategy(db, 999999)
    assert result is None

@pytest.mark.asyncio
async def test_create_from_template(db):
    from app.strategy.service import create_from_template
    result = await create_from_template(db, "ema_crossover")
    assert result is not None
    assert result["name"]
    assert len(result["rules"]) > 0

@pytest.mark.asyncio
async def test_create_from_invalid_template(db):
    from app.strategy.service import create_from_template
    result = await create_from_template(db, "nonexistent_template")
    assert result is None
