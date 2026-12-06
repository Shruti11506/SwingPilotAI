"""Scan orchestration.

Fetch once, evaluate each stock, rank what qualifies, and account for everything
that did not. A scan that lost data reports `partial`, never `completed`.

The engine is deterministic and has no dependency on the frontend or on any AI:
it takes a structured request and returns a structured result, which is what
makes it callable as a tool by the future orchestrator.
"""

import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Protocol, Sequence

from app.analysis.indicators import pct_change
from app.core.logging import get_logger
from app.core.market_config import BENCHMARK_KEY, BROAD_INDICES
from app.data.base import DataUnavailable, ProviderStatus, RateLimited, Series
from app.scanner.custom import CustomCriteria, build_custom_profile
from app.scanner.eligibility import EligibilityConfig, EligibilityResult, check_eligibility
from app.scanner.metrics import RETURN_WINDOWS, StockMetrics, compute_metrics
from app.scanner.profiles import CriterionResult, ScanProfile, get_profile
from app.scanner.ranking import RankedScore, SCORE_DISCLAIMER, score_candidate

logger = get_logger(__name__)


class Provider(Protocol):
    def fetch_many(self, symbols: Sequence[str], names=None, period=None) -> tuple: ...


@dataclass
class Candidate:
    symbol: str
    name: str
    metrics: StockMetrics
    criteria: List[CriterionResult]
    score: RankedScore
    rank: Optional[int] = None

    @property
    def criteria_met(self) -> int:
        return sum(1 for c in self.criteria if c.passed is True)

    @property
    def criteria_unknown(self) -> int:
        return sum(1 for c in self.criteria if c.passed is None)


@dataclass
class RejectedStock:
    symbol: str
    name: str
    stage: str              # "eligibility" | "criteria"
    code: str
    reason: str
    details: List[str] = field(default_factory=list)


@dataclass
class ScanResult:
    scan_id: Optional[int]
    status: str                      # completed | partial | failed
    profile_key: str
    profile_name: str
    universe_key: str
    universe_name: str
    started_at: datetime
    finished_at: datetime
    duration_ms: int
    evaluated: int
    passed: int
    rejected: int
    candidates: List[Candidate] = field(default_factory=list)
    rejections: List[RejectedStock] = field(default_factory=list)
    data_as_of: Optional[date] = None
    source: str = ""
    source_note: str = ""
    delayed: bool = True
    coverage_pct: Optional[float] = None
    failed_symbols: List[str] = field(default_factory=list)
    provider_errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    config: Dict = field(default_factory=dict)
    score_disclaimer: str = SCORE_DISCLAIMER


def _benchmark_returns(series: Optional[Series]) -> Optional[Dict[str, Optional[float]]]:
    if series is None or len(series.bars) < 2:
        return None
    closes = series.closes
    out: Dict[str, Optional[float]] = {}
    for label, back in RETURN_WINDOWS.items():
        if len(closes) > back:
            value = pct_change(closes[-1], closes[-1 - back])
            out[label] = round(value, 2) if value is not None else None
        else:
            out[label] = None
    return out


class ScannerEngine:
    def __init__(self, provider: Provider):
        self.provider = provider

    def scan(
        self,
        symbols: Sequence[str],
        names: Optional[Dict[str, str]] = None,
        profile_key: str = "momentum_breakout",
        custom: Optional[CustomCriteria] = None,
        eligibility: Optional[EligibilityConfig] = None,
        universe_key: str = "custom",
        universe_name: str = "Custom list",
        limit: int = 50,
        today: Optional[date] = None,
    ) -> ScanResult:
        started = datetime.now(timezone.utc)
        clock = time.perf_counter()
        config = eligibility or EligibilityConfig()
        names = names or {}

        profile = self._resolve_profile(profile_key, custom)

        benchmark_spec = next(i for i in BROAD_INDICES if i.key == BENCHMARK_KEY)
        wanted = list(dict.fromkeys([benchmark_spec.symbol, *symbols]))

        provider_errors: List[str] = []
        warnings: List[str] = []
        series_map: Dict[str, Series] = {}
        status = ProviderStatus(source="", note="", requested=len(wanted))

        try:
            series_map, status = self.provider.fetch_many(
                wanted, names={**names, benchmark_spec.symbol: benchmark_spec.name}, period="2y"
            )
        except RateLimited as exc:
            provider_errors.append(f"Rate limited: {exc}")
        except DataUnavailable as exc:
            provider_errors.append(f"Provider failure: {exc}")

        benchmark = series_map.get(benchmark_spec.symbol)
        bench_returns = _benchmark_returns(benchmark)
        if bench_returns is None:
            warnings.append(
                "Benchmark data was unavailable, so relative strength could not be "
                "calculated for any stock."
            )

        candidates: List[Candidate] = []
        rejections: List[RejectedStock] = []
        evaluated = 0

        for symbol in symbols:
            name = names.get(symbol, symbol)
            series = series_map.get(symbol)

            if series is None:
                rejections.append(
                    RejectedStock(
                        symbol, name, "eligibility", "no_data",
                        "The data provider returned nothing for this symbol.",
                    )
                )
                continue

            evaluated += 1
            metrics = compute_metrics(series, bench_returns)

            verdict: EligibilityResult = check_eligibility(metrics, config, today=today)
            if not verdict.eligible:
                first = verdict.rejections[0]
                rejections.append(
                    RejectedStock(
                        symbol, name, "eligibility", first.code, first.message,
                        [r.message for r in verdict.rejections[1:]],
                    )
                )
                continue

            results = profile.evaluate(metrics)
            failed_required = [r for r in results if r.required and r.passed is False]
            unknown_required = [r for r in results if r.required and r.passed is None]

            if failed_required:
                rejections.append(
                    RejectedStock(
                        symbol, name, "criteria", "criteria_not_met",
                        failed_required[0].detail,
                        [r.detail for r in failed_required[1:]],
                    )
                )
                continue
            if unknown_required:
                rejections.append(
                    RejectedStock(
                        symbol, name, "criteria", "criteria_unknown",
                        f"{unknown_required[0].label} could not be evaluated: "
                        f"{unknown_required[0].detail}",
                        [r.detail for r in unknown_required[1:]],
                    )
                )
                continue

            score = score_candidate(metrics, profile.weights)
            if score.total is None:
                rejections.append(
                    RejectedStock(
                        symbol, name, "criteria", "unscoreable",
                        "Passed the criteria but no scoring component could be calculated.",
                    )
                )
                continue

            candidates.append(
                Candidate(symbol=symbol, name=name, metrics=metrics,
                          criteria=results, score=score)
            )

        candidates.sort(key=lambda c: (c.score.total or 0.0, c.symbol), reverse=True)
        for position, candidate in enumerate(candidates[:limit], start=1):
            candidate.rank = position
        candidates = candidates[:limit]

        finished = datetime.now(timezone.utc)
        as_of = benchmark.as_of if benchmark else None
        if as_of is None:
            for series in series_map.values():
                if series.as_of:
                    as_of = series.as_of
                    break

        status_label = "completed"
        if provider_errors:
            status_label = "failed" if not candidates and not rejections else "partial"
        elif status.failed_symbols:
            status_label = "partial"
            warnings.append(
                f"{len(status.failed_symbols)} symbol(s) returned no data and were "
                f"excluded rather than estimated."
            )

        return ScanResult(
            scan_id=None,
            status=status_label,
            profile_key=profile.key,
            profile_name=profile.name,
            universe_key=universe_key,
            universe_name=universe_name,
            started_at=started,
            finished_at=finished,
            duration_ms=int((time.perf_counter() - clock) * 1000),
            evaluated=evaluated,
            passed=len(candidates),
            rejected=len(rejections),
            candidates=candidates,
            rejections=rejections,
            data_as_of=as_of,
            source=status.source,
            source_note=status.note,
            delayed=True,
            coverage_pct=status.coverage_pct,
            failed_symbols=status.failed_symbols[:50],
            provider_errors=provider_errors,
            warnings=warnings,
            config={
                "profile": profile.key,
                "universe": universe_key,
                "limit": limit,
                "eligibility": config.__dict__.copy(),
                "custom": custom.__dict__.copy() if custom else None,
            },
        )

    @staticmethod
    def _resolve_profile(profile_key: str, custom: Optional[CustomCriteria]) -> ScanProfile:
        if profile_key == "custom":
            if custom is None or custom.is_empty():
                raise ValueError(
                    "The custom profile needs at least one criterion. "
                    "Supply criteria or choose a preset profile."
                )
            return build_custom_profile(custom)
        profile = get_profile(profile_key)
        if profile is None:
            raise ValueError(f"Unknown scan profile: {profile_key}")
        return profile
