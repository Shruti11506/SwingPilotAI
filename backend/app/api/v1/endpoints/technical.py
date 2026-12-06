"""Technical Analysis endpoints (sections 17 and 18).

Each route is a thin wrapper over a service function, so the future orchestrator
can call either the HTTP route or the Python function and get the same object.
"""

from dataclasses import asdict
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.logging import get_logger
from app.data.base import DataUnavailable, RateLimited
from app.schemas import technical as schema
from app.services.technical_service import SUPPORTED_TIMEFRAMES, TechnicalService

logger = get_logger(__name__)
router = APIRouter(prefix="/technical", tags=["technical"])


def get_technical_service() -> TechnicalService:
    return TechnicalService()


def _fail(exc: Exception):
    if isinstance(exc, RateLimited):
        raise HTTPException(
            status_code=429,
            detail=(
                f"The market data provider is rate limiting us ({exc}). No analysis is "
                f"returned rather than one built on partial data."
            ),
        )
    if isinstance(exc, DataUnavailable):
        raise HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=400, detail=str(exc))
    logger.exception("Technical endpoint failed")
    raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}")


def _report(service: TechnicalService, symbol: str, timeframe: str, include_candles: bool = True):
    try:
        report = service.analyze_stock(symbol, timeframe=timeframe)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        _fail(exc)
        raise
    return _to_schema(report, include_candles)


def _to_schema(report, include_candles: bool = True) -> schema.TechnicalReportOut:
    data = asdict(report)
    data["data_quality"] = data.get("data_quality")
    if report.structure:
        for key in ("swing_highs", "swing_lows"):
            data["structure"][key] = [
                {"day": p.day, "price": p.price, "kind": p.kind}
                for p in getattr(report.structure, key)[-12:]
            ]
    data["candles"] = (
        [
            {"d": b.day, "o": b.open, "h": b.high, "l": b.low, "c": b.close, "v": b.volume}
            for b in report.candles[-260:]
        ]
        if include_candles
        else []
    )
    return schema.TechnicalReportOut(**data)


@router.get(
    "/analyze/{symbol}",
    response_model=schema.TechnicalReportOut,
    summary="Full technical analysis for one stock",
)
def analyze(
    symbol: str,
    timeframe: schema.Timeframe = Query("daily"),
    candles: bool = Query(True, description="Include OHLCV for charting"),
    service: TechnicalService = Depends(get_technical_service),
):
    return _report(service, symbol, timeframe, candles)


@router.get("/indicators/{symbol}", response_model=schema.IndicatorsOut, summary="Indicator values")
def indicators(symbol: str, timeframe: schema.Timeframe = Query("daily"),
               service: TechnicalService = Depends(get_technical_service)):
    return _report(service, symbol, timeframe, False).indicators


@router.get("/trend/{symbol}", response_model=schema.TrendOut, summary="Trend analysis")
def trend(symbol: str, timeframe: schema.Timeframe = Query("daily"),
          service: TechnicalService = Depends(get_technical_service)):
    return _require(_report(service, symbol, timeframe, False).trend, symbol, "trend")


@router.get("/momentum/{symbol}", response_model=schema.MomentumOut, summary="Momentum analysis")
def momentum(symbol: str, timeframe: schema.Timeframe = Query("daily"),
             service: TechnicalService = Depends(get_technical_service)):
    return _require(_report(service, symbol, timeframe, False).momentum, symbol, "momentum")


@router.get("/volume/{symbol}", response_model=schema.VolumeOut, summary="Volume analysis")
def volume(symbol: str, timeframe: schema.Timeframe = Query("daily"),
           service: TechnicalService = Depends(get_technical_service)):
    return _require(_report(service, symbol, timeframe, False).volume, symbol, "volume")


@router.get("/structure/{symbol}", response_model=schema.StructureOut, summary="Price structure")
def structure(symbol: str, timeframe: schema.Timeframe = Query("daily"),
              service: TechnicalService = Depends(get_technical_service)):
    return _require(_report(service, symbol, timeframe, False).structure, symbol, "structure")


@router.get("/levels/{symbol}", response_model=schema.LevelsOut, summary="Support and resistance")
def levels(symbol: str, timeframe: schema.Timeframe = Query("daily"),
           service: TechnicalService = Depends(get_technical_service)):
    return _require(_report(service, symbol, timeframe, False).levels, symbol, "support/resistance")


@router.get("/volatility/{symbol}", response_model=schema.VolatilityOut, summary="Volatility")
def volatility(symbol: str, timeframe: schema.Timeframe = Query("daily"),
               service: TechnicalService = Depends(get_technical_service)):
    return _require(_report(service, symbol, timeframe, False).volatility, symbol, "volatility")


@router.get("/setups/{symbol}", response_model=schema.SetupScanOut, summary="Detected swing setups")
def setups(symbol: str, timeframe: schema.Timeframe = Query("daily"),
           service: TechnicalService = Depends(get_technical_service)):
    return _require(_report(service, symbol, timeframe, False).setups, symbol, "setups")


@router.get(
    "/trade-levels/{symbol}",
    response_model=schema.TradeLevelsOut,
    summary="Conditional technical levels for one setup",
)
def trade_levels(
    symbol: str,
    setup: str = Query("breakout", description="breakout | pullback | continuation | consolidation"),
    timeframe: schema.Timeframe = Query("daily"),
    service: TechnicalService = Depends(get_technical_service),
):
    report = _report(service, symbol, timeframe, False)
    found = report.trade_levels.get(setup)
    if found is None:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown setup '{setup}'. Known: {', '.join(report.trade_levels)}.",
        )
    return found


@router.get("/score/{symbol}", response_model=schema.ScoreOut, summary="Technical score")
def score(symbol: str, timeframe: schema.Timeframe = Query("daily"),
          service: TechnicalService = Depends(get_technical_service)):
    return _require(_report(service, symbol, timeframe, False).score, symbol, "score")


@router.get("/chart/{symbol}", summary="OHLCV plus overlay series for charting")
def chart(symbol: str, timeframe: schema.Timeframe = Query("daily"),
          service: TechnicalService = Depends(get_technical_service)):
    from app.analysis.indicators import ema_series, macd, rsi_series

    try:
        report = service.analyze_stock(symbol, timeframe=timeframe)
    except Exception as exc:  # noqa: BLE001
        _fail(exc)
        raise

    bars = report.candles[-260:]
    closes = [b.close for b in report.candles]
    offset = len(closes) - len(bars)

    def _tail(series):
        return [None if v is None else round(v, 4) for v in series[offset:]]

    macd_values = macd(closes)
    return {
        "symbol": report.symbol,
        "timeframe": report.timeframe,
        "as_of": report.as_of,
        "source": report.source,
        "delayed": report.delayed,
        "candles": [
            {"d": b.day, "o": b.open, "h": b.high, "l": b.low, "c": b.close, "v": b.volume}
            for b in bars
        ],
        "ema20": _tail(ema_series(closes, 20)),
        "ema50": _tail(ema_series(closes, 50)),
        "ema200": _tail(ema_series(closes, 200)),
        "rsi14": _tail(rsi_series(closes, 14)),
        "macd": {
            "line": _tail(macd_values["line_series"]) if macd_values else [],
            "signal": _tail(macd_values["signal_series"]) if macd_values else [],
            "histogram": _tail(macd_values["histogram_series"]) if macd_values else [],
        } if macd_values else None,
        "zones": [
            {"kind": z.kind, "lower": z.lower, "upper": z.upper, "strength": z.strength}
            for z in (report.levels.support + report.levels.resistance)
        ] if report.levels else [],
    }


@router.post("/compare", response_model=schema.ComparisonOut, summary="Compare several stocks")
def compare(
    request: schema.CompareRequest,
    service: TechnicalService = Depends(get_technical_service),
):
    try:
        comparison = service.compare_stocks(request.symbols, timeframe=request.timeframe)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        _fail(exc)
        raise
    return schema.ComparisonOut(**asdict(comparison))


@router.get("/capabilities", summary="What this engine computes, and what it refuses to")
def capabilities() -> dict:
    from app.technical.scoring import DISCLAIMER as SCORE_DISCLAIMER, WEIGHTS
    from app.technical.trade_levels import DISCLAIMER as LEVELS_DISCLAIMER, MIN_RISK_REWARD

    return {
        "timeframes": list(SUPPORTED_TIMEFRAMES),
        "intraday": (
            "Not offered: the data provider does not serve reliable intraday history for "
            "NSE, so VWAP and intraday studies are absent rather than approximated."
        ),
        "indicators": [
            "SMA 20/50/200", "EMA 20/50/200", "RSI 14 (Wilder)", "MACD 12/26/9",
            "ATR 14 (Wilder)", "ROC 10", "Bollinger Bands 20/2", "ADX 14 with +DI/-DI",
            "Relative volume", "Relative strength versus NIFTY 50",
        ],
        "setups": ["breakout", "pullback", "continuation", "consolidation"],
        "score_weights": WEIGHTS,
        "score_disclaimer": SCORE_DISCLAIMER,
        "levels_disclaimer": LEVELS_DISCLAIMER,
        "minimum_risk_reward": MIN_RISK_REWARD,
        "agent_tools": [
            "analyze_stock", "get_trend", "get_momentum", "get_volume_analysis",
            "get_support_resistance", "get_price_structure", "get_volatility",
            "detect_swing_setups", "evaluate_breakout", "evaluate_pullback",
            "calculate_technical_levels", "get_technical_score", "compare_stocks",
            "get_full_technical_report",
        ],
        "not_included_in_this_phase": [
            "Position sizing and capital allocation",
            "Entry/exit execution or broker orders",
            "Fundamental and news analysis",
            "AI interpretation of any kind",
        ],
    }


def _require(value, symbol: str, what: str):
    if value is None:
        raise HTTPException(
            status_code=422,
            detail=(
                f"{what.capitalize()} could not be calculated for {symbol}: not enough "
                f"usable candles. No substitute values are returned."
            ),
        )
    return value
