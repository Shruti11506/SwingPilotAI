"""Scan orchestration at the service layer.

Resolves a universe into symbols, runs the deterministic engine, and persists
the run when a database is available. Persistence is best-effort: a scan still
returns its results if the database is absent, and says so.
"""

from dataclasses import asdict
from typing import Dict, List, Optional, Tuple

from sqlalchemy import desc, select

from app.core.config import settings
from app.core.logging import get_logger
from app.data.yahoo import YahooProvider
from app.db.session import get_session_factory
from app.models.scanner import ScanResultRow, ScanRun
from app.scanner.custom import CustomCriteria
from app.scanner.eligibility import EligibilityConfig
from app.scanner.engine import ScanResult, ScannerEngine
from app.services.universe_service import UniverseService

logger = get_logger(__name__)


class ScannerService:
    def __init__(self, provider=None, universe_service: Optional[UniverseService] = None):
        self.provider = provider or YahooProvider()
        self.universes = universe_service or UniverseService()
        self.engine = ScannerEngine(self.provider)

    # -- universe resolution -------------------------------------------------
    def resolve_symbols(
        self, universe_key: str, watchlist_id: Optional[int] = None
    ) -> Tuple[List[str], Dict[str, str], str]:
        """Return (yahoo symbols, {symbol: company name}, display name)."""
        if universe_key == "watchlist":
            if watchlist_id is None:
                raise ValueError("Scanning a watchlist requires watchlist_id.")
            plain = self.universes.watchlist_symbols(watchlist_id)
            symbols = [f"{s}.NS" for s in plain]
            return symbols, {f"{s}.NS": s for s in plain}, f"Watchlist {watchlist_id}"

        universe = self.universes.get_universe(universe_key)
        names = {
            f"{c.symbol}.NS": (c.name or c.symbol) for c in universe.constituents
        }
        return universe.yahoo_symbols, names, universe.name

    # -- run -----------------------------------------------------------------
    def run_scan(
        self,
        universe_key: str = "nifty100",
        profile_key: str = "momentum_breakout",
        watchlist_id: Optional[int] = None,
        custom: Optional[CustomCriteria] = None,
        eligibility: Optional[EligibilityConfig] = None,
        limit: int = 50,
        persist: bool = True,
    ) -> ScanResult:
        symbols, names, universe_name = self.resolve_symbols(universe_key, watchlist_id)
        if not symbols:
            raise ValueError(
                f"The '{universe_name}' universe resolved to no symbols, so there is "
                f"nothing to scan."
            )

        result = self.engine.scan(
            symbols=symbols,
            names=names,
            profile_key=profile_key,
            custom=custom,
            eligibility=eligibility,
            universe_key=universe_key,
            universe_name=universe_name,
            limit=limit,
        )

        if persist and settings.database_configured:
            try:
                result.scan_id = self._persist(result)
            except Exception as exc:  # noqa: BLE001 - results still returned
                logger.warning("Could not persist scan: %s", exc)
                result.warnings.append(f"Scan results were not saved: {exc}")
        elif persist:
            result.warnings.append(
                "Scan history was not saved: no database is configured."
            )
        return result

    # -- history -------------------------------------------------------------
    def _persist(self, result: ScanResult) -> int:
        session = get_session_factory()()
        try:
            run = ScanRun(
                started_at=result.started_at,
                finished_at=result.finished_at,
                duration_ms=result.duration_ms,
                status=result.status,
                profile_key=result.profile_key,
                universe_key=result.universe_key,
                evaluated=result.evaluated,
                passed=result.passed,
                rejected=result.rejected,
                data_as_of=result.data_as_of,
                source=result.source or None,
                config=result.config,
                errors={
                    "provider_errors": result.provider_errors,
                    "warnings": result.warnings,
                    "failed_symbols": result.failed_symbols,
                },
            )
            session.add(run)
            session.flush()

            for candidate in result.candidates:
                session.add(
                    ScanResultRow(
                        scan_run_id=run.id,
                        rank=candidate.rank or 0,
                        symbol=candidate.symbol,
                        name=candidate.name,
                        score=candidate.score.total,
                        payload={
                            "metrics": _jsonable(asdict(candidate.metrics)),
                            "score": _jsonable(asdict(candidate.score)),
                            "criteria": [asdict(c) for c in candidate.criteria],
                        },
                    )
                )
            session.commit()
            return run.id
        finally:
            session.close()

    def list_history(self, limit: int = 20) -> List[dict]:
        if not settings.database_configured:
            return []
        session = get_session_factory()()
        try:
            runs = session.scalars(
                select(ScanRun).order_by(desc(ScanRun.started_at)).limit(limit)
            ).all()
            return [
                {
                    "id": r.id,
                    "started_at": r.started_at,
                    "duration_ms": r.duration_ms,
                    "status": r.status,
                    "profile_key": r.profile_key,
                    "universe_key": r.universe_key,
                    "evaluated": r.evaluated,
                    "passed": r.passed,
                    "rejected": r.rejected,
                    "data_as_of": r.data_as_of,
                }
                for r in runs
            ]
        finally:
            session.close()

    def get_run(self, run_id: int) -> Optional[dict]:
        if not settings.database_configured:
            return None
        session = get_session_factory()()
        try:
            run = session.get(ScanRun, run_id)
            if run is None:
                return None
            rows = sorted(run.results, key=lambda r: r.rank)
            return {
                "id": run.id,
                "started_at": run.started_at,
                "finished_at": run.finished_at,
                "duration_ms": run.duration_ms,
                "status": run.status,
                "profile_key": run.profile_key,
                "universe_key": run.universe_key,
                "evaluated": run.evaluated,
                "passed": run.passed,
                "rejected": run.rejected,
                "data_as_of": run.data_as_of,
                "config": run.config,
                "errors": run.errors,
                "results": [
                    {"rank": r.rank, "symbol": r.symbol, "name": r.name,
                     "score": r.score, "payload": r.payload}
                    for r in rows
                ],
            }
        finally:
            session.close()


def _jsonable(value):
    """Dates and nested dataclasses must survive a JSONB round trip."""
    from datetime import date, datetime

    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value
