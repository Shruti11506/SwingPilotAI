"""Sector relative strength, ranking and rotation."""

from app.core.market_config import SectorSpec
from app.analysis.sectors import analyse_sectors
from tests.fixtures.market import make_series, trending

SPECS = [
    SectorSpec("strong", "Strong Sector", "^STRONG"),
    SectorSpec("weak", "Weak Sector", "^WEAK"),
    SectorSpec("missing", "Missing Sector", "^MISSING"),
]


def _data():
    return {
        "^STRONG": make_series("^STRONG", trending(n=150, drift=0.005)),
        "^WEAK": make_series("^WEAK", trending(n=150, drift=-0.004)),
    }


def _benchmark():
    return make_series("^NSEI", trending(n=150, drift=0.001))


def test_stronger_sector_ranks_first():
    analysis = analyse_sectors(_data(), SPECS, _benchmark())
    ranked = {s.key: s.rank for s in analysis.sectors if s.rank}
    assert ranked["strong"] == 1
    assert ranked["weak"] == 2


def test_relative_strength_is_measured_against_the_benchmark():
    analysis = analyse_sectors(_data(), SPECS, _benchmark())
    strong = next(s for s in analysis.sectors if s.key == "strong")
    weak = next(s for s in analysis.sectors if s.key == "weak")
    assert strong.relative_strength["monthly"] > 0
    assert weak.relative_strength["monthly"] < 0


def test_rotation_buckets_are_assigned():
    analysis = analyse_sectors(_data(), SPECS, _benchmark())
    assert "Strong Sector" in analysis.leading
    assert "Weak Sector" in analysis.lagging


def test_missing_sector_is_excluded_not_estimated():
    analysis = analyse_sectors(_data(), SPECS, _benchmark())
    missing = next(s for s in analysis.sectors if s.key == "missing")
    assert missing.available is False
    assert missing.rank is None
    assert missing.score is None
    assert missing.unavailable_reason
    assert any("Missing Sector" in note for note in analysis.evidence)


def test_without_a_benchmark_relative_strength_is_none():
    analysis = analyse_sectors(_data(), SPECS, None)
    strong = next(s for s in analysis.sectors if s.key == "strong")
    assert strong.relative_strength["monthly"] is None
    assert any("Benchmark" in note for note in analysis.evidence)


def test_participation_score_is_bounded():
    analysis = analyse_sectors(_data(), SPECS, _benchmark())
    assert -1.0 <= analysis.participation_score <= 1.0
