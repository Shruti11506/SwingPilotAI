"""Financial ratio and growth arithmetic (Phase 5, steps 2 and 12).

Pure Python. Every function here answers with a MetricValue that either has a
number or states why it has none, because in financial data the reason is as
load-bearing as the figure. Three rules the tests pin down:

  * A zero or missing denominator produces no value, never an infinity and
    never a 0.0 that reads like a real measurement.
  * Percentage growth from a non-positive base is not reported as a
    percentage. "Profit grew 400%" from a loss is arithmetic, not information;
    the direction is reported instead.
  * A ratio whose inputs come from different reporting periods is not computed
    at all. Mixing a current balance sheet with a year-old income statement is
    a silent error, so period alignment is checked first.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from app.data.fundamentals_base import FinancialPeriod, StatementSet

#: Growth is suppressed below this absolute base to avoid percentage explosions
#: on near-zero denominators. It is per field on purpose: a monetary aggregate
#: reported in rupees is noise below 1, but EPS of 0.40 is an ordinary figure
#: for an Indian mid-cap, so applying the same floor to it would wrongly
#: suppress real EPS growth.
MIN_GROWTH_BASE = 1.0
PER_SHARE_GROWTH_BASE = 0.01
MIN_GROWTH_BASE_BY_FIELD = {
    "eps_diluted": PER_SHARE_GROWTH_BASE,
    "eps_basic": PER_SHARE_GROWTH_BASE,
}


@dataclass
class MetricValue:
    """A computed figure, or the reason there isn't one."""

    key: str
    label: str
    value: Optional[float] = None
    unit: str = ""
    period: Optional[str] = None
    reason: Optional[str] = None
    #: The raw inputs used, so any figure can be audited without recomputation.
    inputs: Dict[str, float] = field(default_factory=dict)
    #: Set when a number cannot be given but the direction is still known.
    direction: Optional[str] = None

    @property
    def available(self) -> bool:
        return self.value is not None

    def rounded(self, digits: int = 2) -> Optional[float]:
        return None if self.value is None else round(self.value, digits)


def _missing(key: str, label: str, unit: str, reason: str, period: Optional[str] = None) -> MetricValue:
    return MetricValue(key=key, label=label, unit=unit, reason=reason, period=period)


# --------------------------------------------------------------------------- #
# Primitives
# --------------------------------------------------------------------------- #
def safe_div(numerator: Optional[float], denominator: Optional[float]) -> Optional[float]:
    """Division that refuses rather than raising or returning infinity."""
    if numerator is None or denominator is None:
        return None
    if denominator == 0:
        return None
    out = numerator / denominator
    if out != out or out in (float("inf"), float("-inf")):
        return None
    return out


def growth_pct(
    new: Optional[float], old: Optional[float], min_base: float = MIN_GROWTH_BASE
) -> tuple:
    """Return (percent, reason, direction).

    Percent is None whenever a percentage would mislead: a missing input, a
    non-positive base, or a base too small to produce a meaningful ratio.
    """
    if new is None or old is None:
        return None, "one of the two periods is missing this figure", None
    direction = "up" if new > old else ("down" if new < old else "flat")
    if old <= 0:
        if new > 0:
            return None, "base period was zero or a loss, so percentage growth is not meaningful (turned positive)", "turned_positive"
        if new < old:
            return None, "base period was zero or a loss and the figure fell further; percentage growth is not meaningful", "worsened_loss"
        return None, "base period was zero or a loss; percentage growth is not meaningful", direction
    if abs(old) < min_base:
        return None, f"base period figure is below {min_base}, too small for a meaningful percentage", direction
    return (new - old) / old * 100.0, None, direction


def cagr_pct(latest: Optional[float], earliest: Optional[float], years: float) -> Optional[float]:
    """Compound annual growth. None whenever the maths would be fictional."""
    if latest is None or earliest is None or years <= 0:
        return None
    if earliest <= 0 or latest <= 0:
        return None
    try:
        return ((latest / earliest) ** (1.0 / years) - 1.0) * 100.0
    except (ValueError, OverflowError, ZeroDivisionError):
        return None


# --------------------------------------------------------------------------- #
# Per-period ratios
# --------------------------------------------------------------------------- #
#: key -> (label, unit, numerator field, denominator field, scale)
_SIMPLE_RATIOS = (
    ("operating_margin", "Operating margin", "%", "operating_income", "revenue", 100.0),
    ("net_margin", "Net margin", "%", "net_income", "revenue", 100.0),
    ("gross_margin", "Gross margin", "%", "gross_profit", "revenue", 100.0),
    ("ebitda_margin", "EBITDA margin", "%", "ebitda", "revenue", 100.0),
    ("roe", "Return on equity", "%", "net_income", "equity", 100.0),
    ("debt_to_equity", "Debt to equity", "x", "total_debt", "equity", 1.0),
    ("interest_coverage", "Interest coverage", "x", "ebit", "interest_expense", 1.0),
    ("fcf_margin", "Free cash flow margin", "%", "free_cash_flow", "revenue", 100.0),
    ("cash_conversion", "Operating cash flow / net profit", "x", "operating_cash_flow", "net_income", 1.0),
    ("asset_turnover", "Asset turnover", "x", "revenue", "total_assets", 1.0),
)


def period_metrics(period: Optional[FinancialPeriod]) -> Dict[str, MetricValue]:
    """Every ratio derivable from one period, each with its inputs attached."""
    if period is None:
        return {}
    label = period.label
    out: Dict[str, MetricValue] = {}

    for key, name, unit, num_field, den_field, scale in _SIMPLE_RATIOS:
        numerator = period.get(num_field)
        denominator = period.get(den_field)
        if numerator is None or denominator is None:
            absent = [f for f, v in ((num_field, numerator), (den_field, denominator)) if v is None]
            out[key] = _missing(key, name, unit, f"not reported: {', '.join(absent)}", label)
            continue
        if denominator == 0:
            out[key] = _missing(key, name, unit, f"{den_field} is zero, so the ratio has no value", label)
            continue
        # A negative equity base makes ROE and D/E arithmetically computable but
        # meaningless as a quality signal; say so rather than printing a number.
        if den_field == "equity" and denominator < 0:
            out[key] = MetricValue(
                key=key, label=name, unit=unit, period=label, direction="negative_equity",
                reason="shareholder equity is negative, so this ratio cannot be interpreted",
                inputs={num_field: numerator, den_field: denominator},
            )
            continue
        if key == "interest_coverage" and denominator <= 0:
            out[key] = _missing(
                key, name, unit,
                "no interest expense reported for this period, so coverage is not applicable",
                label,
            )
            continue
        value = safe_div(numerator, denominator)
        out[key] = MetricValue(
            key=key, label=name,
            value=None if value is None else value * scale,
            unit=unit, period=label,
            inputs={num_field: numerator, den_field: denominator},
            reason=None if value is not None else "the division could not be completed",
        )

    # ROCE: EBIT over capital employed. Computed, never presented as reported.
    ebit = period.get("ebit") or period.get("operating_income")
    assets = period.get("total_assets")
    current_liabilities = period.get("current_liabilities")
    if ebit is None or assets is None or current_liabilities is None:
        absent = [
            n for n, v in (("ebit/operating_income", ebit), ("total_assets", assets),
                           ("current_liabilities", current_liabilities)) if v is None
        ]
        out["roce"] = _missing(
            "roce", "Return on capital employed (computed)", "%",
            f"not reported: {', '.join(absent)}", label,
        )
    else:
        employed = assets - current_liabilities
        if employed <= 0:
            out["roce"] = _missing(
                "roce", "Return on capital employed (computed)", "%",
                "capital employed is zero or negative, so ROCE has no value", label,
            )
        else:
            out["roce"] = MetricValue(
                key="roce", label="Return on capital employed (computed)",
                value=ebit / employed * 100.0, unit="%", period=label,
                inputs={"ebit": ebit, "capital_employed": employed},
            )

    # Net debt: a company with more cash than debt is not a leveraged company.
    debt = period.get("total_debt")
    cash = period.get("cash")
    if debt is None:
        out["net_debt"] = _missing("net_debt", "Net debt", "", "total debt not reported", label)
    else:
        net = debt - (cash or 0.0)
        out["net_debt"] = MetricValue(
            key="net_debt", label="Net debt", value=net, unit="", period=label,
            inputs={"total_debt": debt, **({"cash": cash} if cash is not None else {})},
            reason=None if cash is not None else "cash not reported, so this is gross debt",
        )

    for passthrough, name, unit in (
        ("revenue", "Revenue", ""),
        ("net_income", "Net profit", ""),
        ("operating_income", "Operating profit", ""),
        ("ebitda", "EBITDA", ""),
        ("eps_diluted", "EPS (diluted)", ""),
        ("total_debt", "Total debt", ""),
        ("cash", "Cash and equivalents", ""),
        ("operating_cash_flow", "Operating cash flow", ""),
        ("free_cash_flow", "Free cash flow", ""),
        ("capex", "Capital expenditure", ""),
        ("equity", "Shareholder equity", ""),
    ):
        value = period.get(passthrough)
        out[passthrough] = MetricValue(
            key=passthrough, label=name, value=value, unit=unit, period=label,
            reason=None if value is not None else "not reported by the provider for this period",
        )
    return out


# --------------------------------------------------------------------------- #
# Growth across periods
# --------------------------------------------------------------------------- #
#: How far back one step is, per statement kind. Quarterly compares
#: year-on-year (4 quarters) because sequential quarters are seasonal.
YOY_STEP = {"annual": 1, "quarterly": 4, "trailing": 0}


def growth_metric(
    statements: Optional[StatementSet], field_name: str, label: str, step: Optional[int] = None
) -> MetricValue:
    """Year-on-year growth for one field, with both periods named."""
    key = f"{field_name}_growth"
    if statements is None or not statements.ok:
        return _missing(key, f"{label} growth", "%", "no statements were retrieved")

    back = YOY_STEP[statements.kind] if step is None else step
    if back <= 0:
        return _missing(
            key, f"{label} growth", "%",
            "a trailing-twelve-month figure has no prior period to compare against",
        )
    if len(statements.periods) <= back:
        return _missing(
            key, f"{label} growth", "%",
            f"needs {back + 1} {statements.kind} periods, the provider returned "
            f"{len(statements.periods)}",
        )

    newer = statements.periods[0]
    older = statements.periods[back]
    new_value = newer.get(field_name)
    old_value = older.get(field_name)
    value, reason, direction = growth_pct(
        new_value, old_value, MIN_GROWTH_BASE_BY_FIELD.get(field_name, MIN_GROWTH_BASE)
    )
    inputs = {}
    if new_value is not None:
        inputs[newer.label] = new_value
    if old_value is not None:
        inputs[older.label] = old_value
    return MetricValue(
        key=key, label=f"{label} growth", value=value, unit="%",
        period=f"{newer.label} vs {older.label}", reason=reason,
        direction=direction, inputs=inputs,
    )


GROWTH_FIELDS = (
    ("revenue", "Revenue"),
    ("net_income", "Net profit"),
    ("operating_income", "Operating profit"),
    ("eps_diluted", "EPS"),
    ("ebitda", "EBITDA"),
    ("operating_cash_flow", "Operating cash flow"),
)


def growth_metrics(statements: Optional[StatementSet]) -> Dict[str, MetricValue]:
    return {
        f"{field_name}_growth": growth_metric(statements, field_name, label)
        for field_name, label in GROWTH_FIELDS
    }


def series_for(statements: Optional[StatementSet], field_name: str) -> List[tuple]:
    """[(period label, value)] oldest first - the order a chart needs."""
    if statements is None or not statements.ok:
        return []
    return [(p.label, p.get(field_name)) for p in reversed(statements.periods)]


def metric_table(statements: Optional[StatementSet], keys: Sequence[str]) -> Dict[str, List[tuple]]:
    """Several ratios across every period, for the quarterly-trend panel."""
    if statements is None or not statements.ok:
        return {}
    per_period = [(p.label, period_metrics(p)) for p in reversed(statements.periods)]
    return {
        key: [(label, metrics.get(key).value if metrics.get(key) else None) for label, metrics in per_period]
        for key in keys
    }
