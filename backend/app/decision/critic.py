"""Critic / devil's advocate (section 9).

This engine's only job is to try to disprove the trade. It is deliberately not
a second opinion written in prose: it is seventeen structured checks, each one
reading the same retrieved data the bullish case was built from, each one able
to produce a concrete failure scenario.

Independence is structural, not stylistic. The critic never sees the
opportunity score and never sees the decision. It receives the inputs, the
setup and the levels, and reaches its own verdict - so a high opportunity score
cannot soften it, and a FAIL can override a strong-looking plan.

Verdicts: PASS (nothing material found), CAUTION (real concerns the plan
survives), FAIL (at least one issue severe enough to reject the trade).
"""

from dataclasses import dataclass, field
from typing import List, Optional

from app.decision.classify import ClassifiedSetup
from app.decision.inputs import DecisionInputs
from app.decision.levels import TradeLevelPlan
from app.decision.safety import (
    CRITICAL_AVG_TRADED_VALUE,
    MIN_AVG_TRADED_VALUE,
    SafetyReport,
)

VERDICTS = ("PASS", "CAUTION", "FAIL")
SEVERITIES = ("low", "medium", "high", "critical")

#: A stop closer than this to the entry is inside normal daily noise.
TIGHT_STOP_ATR_MULTIPLE = 1.0
#: Resistance closer to the entry than this leaves no room for the first target.
CLOSE_RESISTANCE_PCT = 3.0
#: RSI above this is stretched enough that a mean reversion is as likely as a
#: continuation.
OVEREXTENDED_RSI = 75.0


@dataclass
class Concern:
    key: str
    headline: str
    severity: str                 # low | medium | high | critical
    evidence: str
    failure_scenario: str
    resolved_by: Optional[str] = None

    @property
    def fails(self) -> bool:
        return self.severity == "critical"


@dataclass
class CriticReport:
    symbol: str
    verdict: str = "PASS"
    counter_thesis: str = ""
    concerns: List[Concern] = field(default_factory=list)
    failure_scenarios: List[str] = field(default_factory=list)
    unresolved: List[str] = field(default_factory=list)
    invalidation_conditions: List[str] = field(default_factory=list)
    checks_performed: List[str] = field(default_factory=list)
    checks_skipped: List[str] = field(default_factory=list)
    better_alternative_note: str = ""

    @property
    def critical(self) -> List[Concern]:
        return [c for c in self.concerns if c.severity == "critical"]

    @property
    def high(self) -> List[Concern]:
        return [c for c in self.concerns if c.severity == "high"]

    @property
    def fails(self) -> bool:
        return self.verdict == "FAIL"


def challenge_trade(
    inputs: DecisionInputs,
    setup: Optional[ClassifiedSetup],
    plan: Optional[TradeLevelPlan],
    safety: SafetyReport,
) -> CriticReport:
    """Attack the proposed trade with structured checks. Never raises."""
    out = CriticReport(symbol=inputs.symbol)
    technical = inputs.technical
    add = out.concerns.append
    check = out.checks_performed.append
    skip = out.checks_skipped.append

    # 1. Is there a trade to attack at all? ---------------------------------
    check("Is a setup present and live?")
    if setup is None:
        add(Concern(
            "no_setup", "There is no setup to take", "critical",
            "No named pattern was identified on this chart.",
            "Entering without a setup means entering without a defined invalidation level, "
            "so there is no point at which the trade is known to be wrong.",
        ))
    elif setup.dead:
        add(Concern(
            "setup_dead", f"The setup is already {setup.status}", "critical",
            f"{setup.name}: {setup.status_meaning}",
            "A setup that has failed, expired or been invalidated usually reverses rather "
            "than resuming, so the entry would be on the wrong side of the move.",
        ))

    # 2. Is the stock overextended? -----------------------------------------
    check("Is the stock overextended?")
    momentum = technical.momentum if technical else None
    if momentum is None or momentum.rsi14 is None:
        skip("Overextension (RSI was not available)")
    elif momentum.rsi14 >= OVEREXTENDED_RSI:
        add(Concern(
            "overextended", "The stock is overextended", "high",
            f"RSI is {momentum.rsi14:.1f}, above the {OVEREXTENDED_RSI:.0f} stretch level.",
            "A stock this extended can fall several per cent without damaging its trend, "
            "which is enough to hit a sensibly placed stop before the thesis is wrong.",
        ))

    # 3. Is resistance too close to pay for the stop? -----------------------
    check("Is resistance too close?")
    levels = technical.levels if technical else None
    if levels is None or levels.nearest_resistance is None:
        skip("Resistance proximity (no resistance zone above the price)")
    elif levels.nearest_resistance.distance_pct is not None and abs(
        levels.nearest_resistance.distance_pct
    ) <= CLOSE_RESISTANCE_PCT:
        add(Concern(
            "resistance_close", "Resistance sits immediately above", "high",
            f"The nearest resistance zone is {levels.nearest_resistance.distance_pct:+.1f}% "
            f"away with {levels.nearest_resistance.touches} touch(es).",
            "Price stalls at the zone, the trade goes nowhere while the stop stays exposed, "
            "and the position is closed flat at best.",
        ))

    # 4. Is the breakout weak and 5. is volume insufficient? ----------------
    check("Is the breakout weak or the volume insufficient?")
    volume = technical.volume if technical else None
    if volume is None or volume.relative is None:
        skip("Volume confirmation (volume was not reported)")
        add(Concern(
            "volume_unknown", "Volume confirmation could not be checked", "medium",
            "The provider returned no usable volume, so participation is unverified.",
            "An unconfirmed break is the most common false signal in swing trading, and "
            "here it cannot be ruled out either way.",
        ))
    else:
        breakout_like = setup is not None and setup.key in (
            "breakout", "high_volume_breakout", "range_breakout",
            "consolidation_breakout", "breakout_retest",
        )
        if breakout_like and volume.relative < 1.5:
            add(Concern(
                "weak_breakout_volume", "The break is not carrying volume", "critical",
                f"Volume is {volume.relative:.2f}x its 20-day average, below the 1.5x a "
                f"participated break carries.",
                "Price slips back inside the range within days and the breakout entry becomes "
                "the high of the move - the textbook false breakout.",
            ))
        elif volume.confirms_price is False:
            add(Concern(
                "volume_not_confirming", "Volume is not confirming the move", "high",
                volume.interpretation or f"Volume is {volume.relative:.2f}x its average.",
                "A move without participation reverses more easily, because there is no "
                "accumulated position defending it.",
            ))

    # 6. Is the market environment hostile? ----------------------------------
    check("Is the market environment hostile?")
    market = inputs.market
    if not market.available:
        skip("Market environment (the regime was not retrieved)")
        add(Concern(
            "market_unknown", "The market environment is unknown", "medium",
            market.unavailable_reason or "the regime could not be computed",
            "Setups fail at much higher rates in a falling market, and here it cannot be "
            "established which kind of market this is.",
        ))
    elif market.regime in ("strong_bear",):
        add(Concern(
            "hostile_market", "The market is in a strong bear regime", "critical",
            f"{market.regime_label or market.regime}"
            + (f", {market.breadth_advancing_pct:.0f}% of the universe advancing"
               if market.breadth_advancing_pct is not None else ""),
            "Individual setups fail far more often in a strong bear market regardless of how "
            "the chart looks; the index drags the position with it.",
        ))
    elif market.regime == "bear":
        add(Concern(
            "weak_market", "The market is bearish", "high",
            f"{market.regime_label or market.regime}",
            "A long swing needs the stock to keep outperforming a falling index for the whole "
            "holding period.",
        ))
    if market.volatility_override:
        add(Concern(
            "volatility", "Market volatility is extreme", "high",
            f"Volatility is at the {market.volatility_percentile:.0f}th percentile of its own "
            f"range." if market.volatility_percentile is not None
            else "The volatility override is active.",
            "Stops get hit by noise rather than by the thesis being wrong, so the plan's "
            "invalidation level stops meaning what it says.",
        ))

    # 7. Is the sector losing strength? --------------------------------------
    check("Is the sector losing strength?")
    if market.sector_rotation is None:
        skip("Sector strength (the sector could not be matched)")
    elif market.sector_rotation in ("weakening", "lagging"):
        add(Concern(
            "weak_sector", f"The sector is {market.sector_rotation}", "medium",
            f"{market.sector_name or market.sector_key} is {market.sector_rotation}"
            + (f", ranked {market.sector_rank} of {market.sector_count}"
               if market.sector_rank and market.sector_count else ""),
            "Sector rotation tends to pull constituents with it, so the stock has to fight "
            "its own sector as well as the market.",
        ))

    # 8. Is negative news being overlooked? ----------------------------------
    check("Is negative news being overlooked?")
    news = inputs.news
    if news is None or news.unavailable_reason:
        skip("Negative news (nothing was retrieved)")
        add(Concern(
            "news_blind", "Adverse news cannot be ruled out", "medium",
            (news.unavailable_reason if news else None) or "no news provider returned anything",
            "The thesis rests on price and financials while the news that would contradict it "
            "was never retrieved.",
        ))
    elif news.negative_catalysts:
        severity = "high" if news.high_impact else "medium"
        add(Concern(
            "negative_news", "There is recent negative news", severity,
            "; ".join(news.negative_catalysts[:2]),
            "The chart may not have priced the news in yet, so the setup could be measuring "
            "a level that is about to be repriced.",
        ))

    # 9. Is an earnings event approaching? -----------------------------------
    check("Is an earnings or corporate event approaching?")
    events = inputs.events
    if events is None:
        skip("Upcoming events (the calendar was not retrieved)")
    else:
        days = events.event_risk_within
        if days is not None and 0 <= days <= 3:
            add(Concern(
                "imminent_event", "A high-impact event is imminent", "critical",
                f"A high-importance event is {days} day(s) away.",
                "A results gap can open straight through the stop, so the realised loss is "
                "not the planned loss and the risk/reward above is fiction.",
            ))
        elif days is not None and days <= 10:
            add(Concern(
                "event_near", "A corporate event falls inside the holding period", "medium",
                f"A high-importance event is {days} day(s) away.",
                "The plan may be resolved by the event rather than by the setup.",
            ))

    # 10 and 11. Is the risk/reward misleading, and is the stop sane? -------
    check("Is the risk/reward misleading?")
    rr = plan.risk_reward if plan is not None else None
    if rr is None or not rr.valid:
        skip("Risk/reward (no valid levels were produced)")
    else:
        if rr.risk_reward_worst_fill is not None and rr.risk_reward is not None:
            if rr.risk_reward_worst_fill < rr.threshold <= rr.risk_reward:
                # Severity scales with how bad the worst fill really is. Any
                # entry zone is fill-sensitive, so treating every one of them
                # as a high concern would make a strong verdict unreachable;
                # a worst fill under 1:1 is a different matter, because there
                # the trade risks more than it stands to make.
                upside_down = rr.risk_reward_worst_fill < 1.0
                add(Concern(
                    "rr_depends_on_fill", "The ratio depends on the fill",
                    "high" if upside_down else "medium",
                    f"{rr.risk_reward:.2f}:1 at the zone midpoint but "
                    f"{rr.risk_reward_worst_fill:.2f}:1 at the worst realistic fill.",
                    (
                        "A fill at the top of the zone leaves a trade risking more than it "
                        "stands to make, which is the fill a fast move actually gives you."
                        if upside_down else
                        "A fill at the top of the zone leaves a trade that no longer clears "
                        "its own threshold. A limit order in the lower half of the zone is "
                        "the mitigation; a market order is not."
                    ),
                ))
        check("Is the stop too tight or too wide?")
        atr = technical.volatility.atr14 if technical and technical.volatility else None
        if atr and rr.risk_per_share is not None:
            if rr.risk_per_share < TIGHT_STOP_ATR_MULTIPLE * atr:
                # A stop that sits below a real structural level is close by
                # design - that is the point of a structural stop - so the
                # severity depends on whether there is structure under it.
                structural = any(
                    word in (plan.stop_basis or "").lower()
                    for word in ("swing", "support", "range", "structure", "zone")
                )
                add(Concern(
                    "stop_too_tight", "The stop is inside normal daily noise",
                    "medium" if structural else "high",
                    f"Risk per share is {rr.risk_per_share:.2f} against an ATR of {atr:.2f}"
                    + (f", placed {plan.stop_basis}." if structural else
                       " with no structural level beneath it."),
                    "An ordinary day's range takes the position out before the setup has had a "
                    "chance to work."
                    + (" The level is real, so this is a sizing problem rather than a "
                       "misplaced stop." if structural else ""),
                ))
            elif rr.risk_pct is not None and rr.risk_pct > 10.0:
                add(Concern(
                    "stop_too_wide", "The stop is a long way from the entry", "medium",
                    f"The stop sits {rr.risk_pct:.2f}% below the entry.",
                    "The loss if the level fails is large relative to a swing horizon, and "
                    "the position has to be small enough that the win is immaterial.",
                ))

    # 12. Is the stock illiquid? ---------------------------------------------
    check("Is the stock liquid enough to trade?")
    liquidity = inputs.liquidity
    if liquidity.avg_traded_value_20d is None:
        skip("Liquidity (average traded value was not available)")
    elif liquidity.avg_traded_value_20d < CRITICAL_AVG_TRADED_VALUE:
        add(Concern(
            "illiquid", "The stock is too thin to trade", "critical",
            f"20-day average traded value is about Rs "
            f"{liquidity.avg_traded_value_20d / 1e7:.2f} crore a day.",
            "The entry moves the price, the exit is worse, and a stop becomes a suggestion "
            "rather than a level.",
        ))
    elif liquidity.avg_traded_value_20d < MIN_AVG_TRADED_VALUE:
        add(Concern(
            "thin", "Liquidity is thin", "medium",
            f"20-day average traded value is about Rs "
            f"{liquidity.avg_traded_value_20d / 1e7:.2f} crore a day.",
            "Slippage on both sides eats a meaningful share of the expected reward.",
        ))

    # 13. Is the trade based on stale data? ----------------------------------
    check("Is the data stale?")
    for finding in safety.findings:
        if finding.key in ("price_stale", "price_ageing", "technical_degraded"):
            add(Concern(
                f"stale_{finding.key}", finding.label,
                "critical" if finding.severity == "blocking" else "medium",
                finding.detail,
                "Levels derived from old or degraded data may no longer exist, so the entry "
                "and the stop are being placed on a chart that has moved.",
            ))

    # 14. Are technical and fundamental signals conflicting? -----------------
    check("Do the technical and fundamental views conflict?")
    fundamental = inputs.fundamental
    if fundamental is None or fundamental.unavailable_reason:
        skip("Technical/fundamental conflict (no fundamentals were retrieved)")
    elif fundamental.high_severity_flags:
        add(Concern(
            "red_flags", "The company carries high-severity financial flags", "high",
            "; ".join(fundamental.high_severity_flags[:3]),
            "Balance-sheet risk is not priced by the chart until it is, and it is usually "
            "repriced in a gap rather than a drift.",
        ))
    elif fundamental.quality_score is not None and fundamental.quality_score < 35:
        add(Concern(
            "weak_fundamentals", "The company scores poorly on quality", "medium",
            f"Quality {fundamental.quality_score:.0f}/100 ({fundamental.quality_band}).",
            "A weak company gives the move no fundamental support, so it depends on sentiment "
            "holding for the whole horizon.",
        ))

    # 15. Is there evidence the setup is already invalidated? ----------------
    check("Is the setup already invalidated?")
    if plan is not None and plan.refused_because:
        add(Concern(
            "plan_refused", "The trade plan was refused", "critical",
            "; ".join(plan.refused_because[:2]),
            "There is no entry, stop and target combination here that clears the project's "
            "own validation rules, so any trade taken would be outside the plan.",
        ))

    # 16. Could this be a false breakout? -----------------------------------
    check("Could this be a false breakout?")
    structure = technical.structure if technical else None
    if structure is not None and structure.recent_breakout and volume is not None:
        if volume.relative is not None and volume.relative < 1.2:
            add(Concern(
                "false_breakout_risk", "This has the shape of a false breakout", "high",
                f"A recent breakout on {volume.relative:.2f}x average volume.",
                "Price re-enters the range and the breakout high becomes resistance, trapping "
                "the entry above it.",
            ))

    # 17. Is there a better alternative? -------------------------------------
    check("Is there a better alternative candidate?")
    out.better_alternative_note = (
        "This engine evaluates one symbol, so it cannot say whether a better candidate "
        "exists. Run the comparison endpoint over several symbols to answer that."
    )

    # --- verdict -------------------------------------------------------------
    out.failure_scenarios = [c.failure_scenario for c in out.concerns]
    out.unresolved = [
        f"{c.headline}: {c.evidence}" for c in out.concerns if c.resolved_by is None
    ]
    if setup is not None:
        out.invalidation_conditions.extend(setup.invalidation)
    if plan is not None:
        out.invalidation_conditions.extend(plan.invalidation)

    critical = out.critical
    high = out.high
    if critical:
        out.verdict = "FAIL"
    elif len(high) >= 2:
        out.verdict = "FAIL"
    elif high or len(out.concerns) >= 3:
        out.verdict = "CAUTION"
    else:
        out.verdict = "PASS"

    if critical:
        out.counter_thesis = (
            "This trade should not be taken. "
            + " ".join(f"{c.headline}: {c.evidence}" for c in critical[:3])
        )
    elif out.concerns:
        out.counter_thesis = (
            "The case against this trade: "
            + " ".join(f"{c.headline} - {c.evidence}" for c in out.concerns[:4])
        )
    else:
        out.counter_thesis = (
            f"All {len(out.checks_performed)} challenge checks were run and none found a "
            f"material objection on the retrieved data."
            + (
                f" {len(out.checks_skipped)} check(s) could not run, so this is not a clean "
                f"bill of health: " + "; ".join(out.checks_skipped[:3]) + "."
                if out.checks_skipped else ""
            )
        )
    return out
