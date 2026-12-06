"""Service-level behaviour: partial data, caching and provenance."""

from datetime import date

from app.core.market_config import BROAD_INDICES, SECTORS, VIX_SYMBOL
from app.data.universe import Universe
from app.services.market_service import MarketService
from tests.fixtures.market import FakeProvider, make_series, trending, wavy


def _universe():
    return Universe(
        symbols=[f"UP{i}" for i in range(5)],
        name="TEST",
        source="fixture",
        as_of=date(2026, 11, 1),
        is_fallback=True,
    )


def _partial_series():
    """Benchmark and two sectors only - everything else is missing."""
    series = {BROAD_INDICES[0].symbol: make_series(BROAD_INDICES[0].symbol, wavy(n=300))}
    for spec in SECTORS[:2]:
        series[spec.symbol] = make_series(spec.symbol, trending(n=300, drift=0.002))
    for i in range(5):
        series[f"UP{i}.NS"] = make_series(f"UP{i}.NS", trending(n=300, drift=0.002))
    return series


def test_missing_symbols_are_reported_not_hidden():
    service = MarketService(provider=FakeProvider(_partial_series()), universe=_universe())
    overview = service.build_overview()
    assert overview.source.failed_symbols
    assert overview.source.coverage_pct is not None
    assert overview.source.coverage_pct < 100


def test_missing_sectors_are_marked_unavailable():
    service = MarketService(provider=FakeProvider(_partial_series()), universe=_universe())
    overview = service.build_overview()
    unavailable = [s for s in overview.sectors.sectors if not s.available]
    assert unavailable
    assert all(s.unavailable_reason for s in unavailable)
    assert all(s.rank is None for s in unavailable)


def test_missing_vix_is_disclosed():
    service = MarketService(provider=FakeProvider(_partial_series()), universe=_universe())
    overview = service.build_overview()
    assert overview.volatility.vix is None
    assert any("VIX" in note for note in overview.volatility.unavailable)
    assert VIX_SYMBOL in overview.source.failed_symbols


def test_universe_fallback_status_is_surfaced():
    service = MarketService(provider=FakeProvider(_partial_series()), universe=_universe())
    overview = service.build_overview()
    assert overview.breadth.universe_is_fallback is True
    assert overview.breadth.universe_as_of == date(2026, 11, 1)


def test_as_of_comes_from_the_newest_bar_not_the_clock():
    service = MarketService(provider=FakeProvider(_partial_series()), universe=_universe())
    overview = service.build_overview()
    benchmark = next(i for i in overview.indices if i.key == BROAD_INDICES[0].key)
    assert overview.source.as_of == benchmark.as_of


def test_regime_confidence_drops_when_inputs_are_missing():
    service = MarketService(provider=FakeProvider({}), universe=_universe())
    overview = service.build_overview()
    assert overview.regime.confidence == 0.0
    assert overview.regime.classification == "unavailable"


def test_cached_breadth_never_leaks_between_providers():
    """Regression: a global cache keyed only by universe name let a starved
    provider serve breadth fetched by a different provider, producing a
    confident regime beside an 'unavailable' data source."""
    from app.data.cache import market_cache

    market_cache.clear()
    warm = MarketService(provider=FakeProvider(_partial_series()), universe=_universe())
    warm.build_overview()

    starved = MarketService(provider=FakeProvider({}), universe=_universe())
    overview = starved.build_overview()

    assert overview.breadth.participation == "unavailable"
    assert overview.regime.classification == "unavailable"
    assert overview.regime.confidence == 0.0


def test_breadth_is_withheld_when_the_provider_returns_nothing():
    from app.data.cache import market_cache

    market_cache.clear()
    service = MarketService(provider=FakeProvider({}), universe=_universe())
    overview = service.build_overview()
    assert any("withheld" in note for note in overview.breadth.unavailable)
