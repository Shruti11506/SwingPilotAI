"""Scanner endpoints.

This is the agent-callable surface: structured request in, structured result
out, deterministic, with no dependency on the UI or on any model.
"""

from dataclasses import asdict
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException

from app.core.logging import get_logger
from app.data.base import DataUnavailable, RateLimited
from app.scanner.custom import SUPPORTED_CUSTOM_CRITERIA, CustomCriteria
from app.scanner.eligibility import EligibilityConfig
from app.scanner.profiles import list_profiles
from app.scanner.ranking import SCORE_DISCLAIMER
from app.schemas import scanner as schema
from app.services.scanner_service import ScannerService
from app.services.universe_service import PersistenceUnavailable, UniverseService

logger = get_logger(__name__)
router = APIRouter(prefix="/scanner", tags=["scanner"])


def get_scanner_service() -> ScannerService:
    return ScannerService()


def _eligibility(overrides: Optional[schema.EligibilityOverrides]) -> EligibilityConfig:
    config = EligibilityConfig()
    if overrides:
        for key, value in overrides.model_dump(exclude_none=True).items():
            setattr(config, key, value)
    return config


def _to_candidate(candidate, marks) -> schema.CandidateInfo:
    plain_symbol = candidate.symbol.replace(".NS", "")
    return schema.CandidateInfo(
        rank=candidate.rank,
        symbol=candidate.symbol,
        name=candidate.name,
        score=schema.ScoreInfo(**asdict(candidate.score)),
        metrics=schema.MetricsInfo(**asdict(candidate.metrics)),
        criteria=[schema.CriterionOutcomeInfo(**asdict(c)) for c in candidate.criteria],
        mark=marks.get(plain_symbol),
    )


@router.get("/profiles", response_model=List[schema.ProfileInfo], summary="Available scan profiles")
def profiles() -> List[schema.ProfileInfo]:
    out = [
        schema.ProfileInfo(
            key=p.key,
            name=p.name,
            description=p.description,
            caveat=p.caveat,
            criteria=[
                schema.ProfileCriterion(key=c.key, label=c.label, required=c.required)
                for c in p.criteria
            ],
            weights=p.weights,
        )
        for p in list_profiles()
    ]
    out.append(
        schema.ProfileInfo(
            key="custom",
            name="Custom Scanner",
            description="Combine any of the supported criteria below.",
            caveat="Only criteria the data provider can support are offered.",
            criteria=[],
            weights={},
        )
    )
    return out


@router.get("/custom-criteria", summary="Criteria the custom profile supports")
def custom_criteria() -> dict:
    return {
        "criteria": SUPPORTED_CUSTOM_CRITERIA,
        "note": (
            "Filters that cannot be computed from the available data are not listed, "
            "rather than shown as non-functional controls."
        ),
    }


@router.post("/scan", response_model=schema.ScanResponse, summary="Run a scan")
def run_scan(
    request: schema.ScanRequest,
    service: ScannerService = Depends(get_scanner_service),
) -> schema.ScanResponse:
    try:
        result = service.run_scan(
            universe_key=request.universe,
            profile_key=request.profile,
            watchlist_id=request.watchlist_id,
            custom=CustomCriteria(**request.custom.model_dump()) if request.custom else None,
            eligibility=_eligibility(request.eligibility),
            limit=request.limit,
            persist=request.persist,
        )
    except PersistenceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RateLimited as exc:
        raise HTTPException(
            status_code=429,
            detail=(
                f"The market data provider is rate limiting us ({exc}). No partial "
                f"results are shown rather than presenting an incomplete scan as complete."
            ),
        )
    except DataUnavailable as exc:
        raise HTTPException(status_code=503, detail=f"Market data unavailable: {exc}")

    marks = {}
    try:
        marks = UniverseService().list_marks()
    except Exception:  # noqa: BLE001 - marks are optional decoration
        marks = {}

    return schema.ScanResponse(
        scan_id=result.scan_id,
        status=result.status,
        profile_key=result.profile_key,
        profile_name=result.profile_name,
        universe_key=result.universe_key,
        universe_name=result.universe_name,
        started_at=result.started_at,
        finished_at=result.finished_at,
        duration_ms=result.duration_ms,
        evaluated=result.evaluated,
        passed=result.passed,
        rejected=result.rejected,
        candidates=[_to_candidate(c, marks) for c in result.candidates],
        rejections=[schema.RejectionInfo(**asdict(r)) for r in result.rejections],
        data_as_of=result.data_as_of,
        source=result.source or None,
        source_note=result.source_note or None,
        delayed=result.delayed,
        coverage_pct=result.coverage_pct,
        failed_symbols=result.failed_symbols,
        provider_errors=result.provider_errors,
        warnings=result.warnings,
        config=result.config,
        score_disclaimer=result.score_disclaimer,
    )


@router.get("/history", response_model=List[schema.ScanHistoryEntry], summary="Previous scans")
def history(limit: int = 20, service: ScannerService = Depends(get_scanner_service)):
    return service.list_history(limit)


@router.get("/history/{scan_id}", summary="A saved scan with its results")
def get_scan(scan_id: int, service: ScannerService = Depends(get_scanner_service)) -> dict:
    run = service.get_run(scan_id)
    if run is None:
        raise HTTPException(
            status_code=404,
            detail="No saved scan with that id, or no database is configured.",
        )
    return run


@router.get("/score-method", summary="How the screening score is produced")
def score_method() -> dict:
    from app.scanner.ranking import COMPONENT_LABELS

    return {
        "disclaimer": SCORE_DISCLAIMER,
        "components": [
            {"key": key, "label": label} for key, label in COMPONENT_LABELS.items()
        ],
        "method": (
            "Each component is normalised to 0-1, weighted by the profile, and the "
            "weighted mean is scaled to 0-100. Components with no data are dropped and "
            "the remaining weights renormalised, then a data-quality factor is applied."
        ),
        "profiles": {p.key: p.weights for p in list_profiles()},
    }
