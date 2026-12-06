"""Valuation analysis (Phase 5, step 3).

The brief's five cautions are implemented as behaviour, not as prose attached
to a number:

  * Low valuation does not mean a good investment - the assessment labels a low
    multiple as "cheap on this multiple" and pairs it with the quality and
    red-flag evidence, never with an approving verdict.
  * High valuation introduces risk - stated as the risk it is, in a dedicated
    risk list.
  * Negative earnings make P/E meaningless - a negative-EPS P/E is refused, not
    printed as a large or negative number.
  * Sector comparison needs relevant peers - with fewer than MIN_PEERS it is
    declined instead of computed against a thin sample.
  * Historical comparison needs real history - the provider serves at most four
    annual periods, so a four-point sample is reported as a sample, never as a
    valuation band.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple

from app.data.fundamentals_base import StatementSet, ValuationInputs
from app.fundamentals.metrics import MetricValue, safe_div

#: Below this, a peer comparison is a coincidence rather than a distribution.
MIN_PEERS = 3
#: PEG is only informative in this growth window.
PEG_MIN_GROWTH, PEG_MAX_GROWTH = 5.0, 60.0

PE_BANDS = ((10, "low"), (20, "moderate"), (35, "elevated"), (60, "high"))
PB_BANDS = ((1.0, "low"), (3.0, "moderate"), (6.0, "elevated"), (10.0, "high"))
EV_EBITDA_BANDS = ((8, "low"), (15, "moderate"), (25, "elevated"), (40, "high"))


def _round(value: Optional[float], digits: int = 2) -> Optional[float]:
    """Multiples are read, not recomputed from, so they are rounded on the way out."""
    return None if value is None else round(value, digits)


def _band(value: Optional[float], bands: Sequence[Tuple[float, str]]) -> Optional[str]:
    if value is None:
        return None
    for upper, label in bands:
        if value < upper:
            return label
    return "very high"


@dataclass
class ValuationMultiple:
    key: str
    label: str
    value: Optional[float] = None
    band: Optional[str] = None
    basis: Optional[str] = None
    reason: Optional[str] = None
    inputs: Dict[str, float] = field(default_factory=dict)

    @property
    def available(self) -> bool:
        return self.value is not None


@dataclass
class PeerComparison:
    key: str
    label: str
    subject: Optional[float] = None
    peer_median: Optional[float] = None
    peer_count: int = 0
    position: Optional[str] = None
    reason: Optional[str] = None
    peers_used: List[str] = field(default_factory=list)


@dataclass
class HistoricalValuation:
    key: str
    label: str
    samples: List[Tuple[str, Optional[float]]] = field(default_factory=list)
    current: Optional[float] = None
    sample_median: Optional[float] = None
    position: Optional[str] = None
    reason: Optional[str] = None
    limitation: Optional[str] = None


@dataclass
class ValuationAssessment:
    symbol: str
    multiples: List[ValuationMultiple] = field(default_factory=list)
    market_cap: Optional[float] = None
    market_cap_band: Optional[str] = None
    peers: List[PeerComparison] = field(default_factory=list)
    historical: List[HistoricalValuation] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    observations: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    summary: str = ""
    source: Optional[str] = None

    def multiple(self, key: str) -> Optional[ValuationMultiple]:
        return next((m for m in self.multiples if m.key == key), None)


def _market_cap_band(market_cap: Optional[float]) -> Optional[str]:
    """SEBI-style buckets in rupees. Labels only; no claim about index inclusion."""
    if market_cap is None:
        return None
    crore = market_cap / 1e7
    if crore >= 85_000:
        return "large cap (approx)"
    if crore >= 28_000:
        return "mid cap (approx)"
    if crore >= 5_000:
        return "small cap (approx)"
    return "micro cap (approx)"


def assess_valuation(
    symbol: str,
    valuation: Optional[ValuationInputs],
    statements: Optional[StatementSet] = None,
    earnings_growth: Optional[MetricValue] = None,
    price_history: Optional[Sequence[Tuple[date, float]]] = None,
    peer_valuations: Optional[Dict[str, ValuationInputs]] = None,
) -> ValuationAssessment:
    out = ValuationAssessment(symbol=symbol, source=valuation.source if valuation else None)

    if valuation is None:
        out.summary = (
            "No valuation inputs were retrieved, so no multiple can be reported. Price "
            "without earnings or book value is not a valuation."
        )
        out.limitations.append("valuation inputs unavailable from the provider")
        return out

    latest = statements.latest if statements and statements.ok else None
    eps = valuation.trailing_eps
    if eps is None and latest is not None:
        eps = latest.get("eps_diluted")

    # --- P/E ----------------------------------------------------------------
    if eps is not None and eps <= 0:
        out.multiples.append(
            ValuationMultiple(
                key="pe", label="P/E (trailing)",
                reason=(
                    f"trailing EPS is {eps:.2f}, so a P/E would be negative or infinite. "
                    f"A loss-making company has no meaningful earnings multiple."
                ),
                inputs={"trailing_eps": eps},
            )
        )
        out.observations.append(
            "Earnings are negative, so earnings-based multiples are withheld. Book value "
            "and cash flow are the usable anchors here."
        )
    elif valuation.trailing_pe is not None:
        out.multiples.append(
            ValuationMultiple(
                key="pe", label="P/E (trailing)", value=valuation.trailing_pe,
                band=_band(valuation.trailing_pe, PE_BANDS),
                basis="provider-reported trailing P/E",
            )
        )
    elif valuation.price is not None and eps is not None and eps > 0:
        computed = _round(safe_div(valuation.price, eps))
        out.multiples.append(
            ValuationMultiple(
                key="pe", label="P/E (computed)", value=computed,
                band=_band(computed, PE_BANDS),
                basis=f"price {valuation.price:.2f} / diluted EPS {eps:.2f}",
                inputs={"price": valuation.price, "eps_diluted": eps},
            )
        )
    else:
        out.multiples.append(
            ValuationMultiple(key="pe", label="P/E", reason="neither a reported P/E nor price and EPS were available")
        )

    if valuation.forward_pe is not None:
        out.multiples.append(
            ValuationMultiple(
                key="forward_pe", label="P/E (forward)", value=valuation.forward_pe,
                band=_band(valuation.forward_pe, PE_BANDS),
                basis="provider consensus estimate - an estimate, not a measurement",
            )
        )

    # --- P/B ----------------------------------------------------------------
    book = valuation.book_value_per_share
    if valuation.price_to_book is not None:
        out.multiples.append(
            ValuationMultiple(
                key="pb", label="P/B", value=valuation.price_to_book,
                band=_band(valuation.price_to_book, PB_BANDS), basis="provider-reported",
            )
        )
    elif valuation.price is not None and book is not None and book > 0:
        computed = _round(safe_div(valuation.price, book))
        out.multiples.append(
            ValuationMultiple(
                key="pb", label="P/B (computed)", value=computed,
                band=_band(computed, PB_BANDS),
                basis=f"price {valuation.price:.2f} / book value {book:.2f}",
                inputs={"price": valuation.price, "book_value_per_share": book},
            )
        )
    else:
        reason = "book value per share not reported"
        if book is not None and book <= 0:
            reason = f"book value per share is {book:.2f}; a non-positive book value makes P/B meaningless"
        out.multiples.append(ValuationMultiple(key="pb", label="P/B", reason=reason))

    # --- EV/EBITDA ----------------------------------------------------------
    ebitda = latest.get("ebitda") if latest else None
    if valuation.ev_to_ebitda is not None:
        out.multiples.append(
            ValuationMultiple(
                key="ev_ebitda", label="EV/EBITDA", value=valuation.ev_to_ebitda,
                band=_band(valuation.ev_to_ebitda, EV_EBITDA_BANDS), basis="provider-reported",
            )
        )
    elif valuation.enterprise_value is not None and ebitda is not None and ebitda > 0:
        computed = _round(safe_div(valuation.enterprise_value, ebitda))
        out.multiples.append(
            ValuationMultiple(
                key="ev_ebitda", label="EV/EBITDA (computed)", value=computed,
                band=_band(computed, EV_EBITDA_BANDS),
                basis=f"enterprise value / {latest.label} EBITDA",
                inputs={"enterprise_value": valuation.enterprise_value, "ebitda": ebitda},
            )
        )
    else:
        reason = "enterprise value or EBITDA not reported"
        if ebitda is not None and ebitda <= 0:
            reason = f"EBITDA is {ebitda:.0f}; a non-positive EBITDA makes EV/EBITDA meaningless"
        out.multiples.append(ValuationMultiple(key="ev_ebitda", label="EV/EBITDA", reason=reason))

    # --- PEG, only where growth makes it informative -----------------------
    pe = out.multiple("pe")
    growth_value = earnings_growth.value if earnings_growth and earnings_growth.available else None
    if pe and pe.available and growth_value is not None:
        if growth_value < PEG_MIN_GROWTH:
            out.multiples.append(
                ValuationMultiple(
                    key="peg", label="PEG",
                    reason=(
                        f"measured earnings growth is {growth_value:.1f}%, below "
                        f"{PEG_MIN_GROWTH:.0f}%. PEG divides by growth, so at low growth it "
                        f"explodes and stops being informative."
                    ),
                )
            )
        elif growth_value > PEG_MAX_GROWTH:
            out.multiples.append(
                ValuationMultiple(
                    key="peg", label="PEG",
                    reason=(
                        f"measured earnings growth is {growth_value:.1f}%, above "
                        f"{PEG_MAX_GROWTH:.0f}%. Extrapolating a growth rate that high into a "
                        f"multiple would flatter the valuation."
                    ),
                )
            )
        else:
            computed = _round(safe_div(pe.value, growth_value))
            out.multiples.append(
                ValuationMultiple(
                    key="peg", label="PEG (computed)", value=computed,
                    band="low" if computed is not None and computed < 1 else ("moderate" if computed is not None and computed < 2 else "elevated"),
                    basis=(
                        f"P/E {pe.value:.1f} / measured earnings growth {growth_value:.1f}% "
                        f"({earnings_growth.period if earnings_growth else 'n/a'}). Uses growth "
                        f"SwingPilot measured, not an analyst forecast."
                    ),
                    inputs={"pe": pe.value, "earnings_growth_pct": growth_value},
                )
            )
    else:
        out.multiples.append(
            ValuationMultiple(
                key="peg", label="PEG",
                reason=(
                    "needs both a usable P/E and a measured earnings growth rate"
                    + (f"; growth: {earnings_growth.reason}" if earnings_growth and earnings_growth.reason else "")
                ),
            )
        )

    # --- Market cap ---------------------------------------------------------
    out.market_cap = valuation.market_cap
    out.market_cap_band = _market_cap_band(valuation.market_cap)
    if valuation.market_cap is None:
        out.limitations.append("market capitalisation not reported by the provider")

    # --- Historical sample --------------------------------------------------
    out.historical.append(_historical_pe(statements, price_history, pe))

    # --- Peers --------------------------------------------------------------
    out.peers = _peer_comparisons(valuation, peer_valuations)

    # --- Risks and observations --------------------------------------------
    for multiple in out.multiples:
        if not multiple.available or multiple.band is None:
            continue
        if multiple.band in ("high", "very high"):
            out.risks.append(
                f"{multiple.label} of {multiple.value:.1f} is in the {multiple.band} band. A "
                f"high multiple prices in execution; a disappointment has further to fall."
            )
        elif multiple.band == "low":
            out.observations.append(
                f"{multiple.label} of {multiple.value:.1f} is in the low band. A low multiple "
                f"is not by itself a reason to buy - it can equally reflect declining "
                f"earnings, leverage or governance concerns, which the quality and red-flag "
                f"sections cover."
            )

    if not any(m.available for m in out.multiples):
        out.summary = (
            "No valuation multiple could be computed from the retrieved data, so the stock "
            "is neither cheap nor expensive on this evidence - it is unmeasured."
        )
    else:
        available = [m for m in out.multiples if m.available]
        out.summary = (
            "Valuation on "
            + ", ".join(f"{m.label} {m.value:.1f} ({m.band})" for m in available if m.band)
            + ". Multiples describe what the market is paying; they do not say whether that "
            "price is justified. Read them against the quality score and the red flags."
        )
    return out


def _historical_pe(
    statements: Optional[StatementSet],
    price_history: Optional[Sequence[Tuple[date, float]]],
    current_pe: Optional[ValuationMultiple],
) -> HistoricalValuation:
    """P/E at each annual period end, from real closes and real EPS - or nothing."""
    out = HistoricalValuation(key="historical_pe", label="P/E at past period ends")
    if statements is None or not statements.ok or statements.kind != "annual":
        out.reason = "needs the annual statement set, which was not retrieved"
        return out
    if not price_history:
        out.reason = "needs daily price history, which was not supplied to this call"
        return out

    sorted_prices = sorted(price_history)
    samples: List[Tuple[str, Optional[float]]] = []
    for period in reversed(statements.periods):
        eps = period.get("eps_diluted")
        if eps is None or eps <= 0:
            samples.append((period.label, None))
            continue
        # The last close at or before the period end: a real traded price.
        close = next((p for d, p in reversed(sorted_prices) if d <= period.end_date), None)
        samples.append((period.label, round(close / eps, 2) if close else None))

    out.samples = samples
    usable = [v for _, v in samples if v is not None]
    if not usable:
        out.reason = (
            "no period had both a positive diluted EPS and a price on or before its end date"
        )
        return out

    out.sample_median = round(sorted(usable)[len(usable) // 2], 2)
    out.current = current_pe.value if current_pe and current_pe.available else None
    if out.current is not None and out.sample_median:
        ratio = out.current / out.sample_median
        out.position = (
            "below its own sample" if ratio < 0.85
            else "in line with its own sample" if ratio <= 1.15
            else "above its own sample"
        )
    out.limitation = (
        f"{len(usable)} usable annual sample(s). The provider serves at most four annual "
        f"periods, so this is a handful of year-end snapshots, not a valuation band, and it "
        f"says nothing about where the multiple traded between those dates."
    )
    return out


def _peer_comparisons(
    subject: ValuationInputs, peer_valuations: Optional[Dict[str, ValuationInputs]]
) -> List[PeerComparison]:
    """Median-based peer position, declined when the peer sample is too thin."""
    specs = (
        ("pe", "P/E vs peers", "trailing_pe"),
        ("pb", "P/B vs peers", "price_to_book"),
        ("ev_ebitda", "EV/EBITDA vs peers", "ev_to_ebitda"),
    )
    if not peer_valuations:
        return [
            PeerComparison(
                key=key, label=label,
                reason=(
                    "no peer valuations were supplied. A sector comparison needs peers from "
                    "the same industry, fetched individually; it is declined rather than "
                    "approximated from an index."
                ),
            )
            for key, label, _ in specs
        ]

    out: List[PeerComparison] = []
    for key, label, attr in specs:
        subject_value = getattr(subject, attr, None)
        peers = {
            symbol: getattr(inputs, attr)
            for symbol, inputs in peer_valuations.items()
            if getattr(inputs, attr, None) is not None and getattr(inputs, attr) > 0
        }
        if subject_value is None or subject_value <= 0:
            out.append(
                PeerComparison(
                    key=key, label=label, peer_count=len(peers),
                    reason=f"this company has no usable {label.split(' vs ')[0]} to compare",
                )
            )
            continue
        if len(peers) < MIN_PEERS:
            out.append(
                PeerComparison(
                    key=key, label=label, subject=round(subject_value, 2), peer_count=len(peers),
                    peers_used=sorted(peers),
                    reason=(
                        f"only {len(peers)} peer(s) had this multiple; at least {MIN_PEERS} are "
                        f"needed before a median means anything"
                    ),
                )
            )
            continue
        values = sorted(peers.values())
        median = values[len(values) // 2]
        ratio = subject_value / median if median else None
        out.append(
            PeerComparison(
                key=key, label=label, subject=round(subject_value, 2),
                peer_median=round(median, 2), peer_count=len(peers),
                peers_used=sorted(peers),
                position=(
                    None if ratio is None
                    else "cheaper than peers" if ratio < 0.85
                    else "in line with peers" if ratio <= 1.15
                    else "more expensive than peers"
                ),
            )
        )
    return out
