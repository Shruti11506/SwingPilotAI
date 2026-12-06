"""Phase 6 decision service (sections 2-14).

The only module in Phase 6 that fetches anything. It gathers the analysis
Phases 2-5 already produce, flattens it into the plain inputs the decision
engines consume, and exposes the named, side-effect-free tools the future
Orchestrator will call.

Two rules it keeps:

  * **Per-section failure, never total failure.** Each source is fetched inside
    its own try block and a failure is recorded as a reason rather than raised,
    because a decision made on four of five sources - and saying so - is more
    useful than no decision at all. The one exception is price: without it
    there is nothing to plan, so the engines report that and refuse.
  * **No arithmetic here.** This module routes data. Every number comes from an
    engine in app.decision or from Phases 2-5.
"""

from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Sequence, Tuple

from app.core.config import settings
from app.core.logging import get_logger
from app.core.market_config import SECTORS
from app.data.base import DataUnavailable, RateLimited
from app.data.cache import market_cache
from app.decision.classify import SetupClassification, classify_setups
from app.decision.critic import CriticReport, challenge_trade
from app.decision.decision import TradeDecision, make_decision
from app.decision.inputs import (
    DecisionInputs,
    LiquidityContext,
    MarketContext,
    UserPreferences,
)
from app.decision.levels import TradeLevelPlan, generate_levels
from app.decision.opportunity import OpportunityEvaluation, evaluate_opportunity
from app.decision.plan import TradePlan, build_trade_plan
from app.decision.ranking import (
    CandidateComparison,
    RankedCandidate,
    compare_candidates,
)
from app.decision.reasoning import deterministic_reasoning, grounding_context
from app.decision.riskreward import RiskReward, calculate_risk_reward
from app.decision.safety import SafetyReport, evaluate_safety
from app.decision.scenarios import BudgetScenario, generate_scenarios
from app.decision.signals import FusionResult, fuse_signals
from app.research import ai
from app.research.combined import FundamentalView, NewsView, fundamental_view, news_view
from app.services.fundamental_service import FundamentalService
from app.services.market_service import MarketService
from app.services.news_service import NewsService
from app.services.technical_service import TechnicalService

logger = get_logger(__name__)

#: How long an assembled input set is reused. Short, because a decision read
#: from stale inputs is the failure mode this whole phase exists to avoid.
INPUTS_CACHE_TTL = 300
#: Hard cap on a comparison request, so one call cannot fan out indefinitely.
MAX_COMPARISON_SYMBOLS = 8


class DecisionService:
    def __init__(
        self,
        technical: Optional[TechnicalService] = None,
        fundamental: Optional[FundamentalService] = None,
        news: Optional[NewsService] = None,
        market: Optional[MarketService] = None,
    ) -> None:
        self.technical = technical or TechnicalService()
        self.fundamental = fundamental or FundamentalService()
        self.news = news or NewsService()
        self.market = market or MarketService()

    # -- helpers --------------------------------------------------------------
    def yahoo_symbol(self, symbol: str) -> str:
        return self.technical._yahoo_symbol(symbol)  # noqa: SLF001 - one shared rule

    def _sector_for(self, sector_name: Optional[str]) -> Optional[str]:
        """Map a provider's industry string onto a configured sector key."""
        if not sector_name:
            return None
        lowered = sector_name.lower()
        for spec in SECTORS:
            if spec.key in lowered or spec.name.lower() in lowered:
                return spec.key
        # A few provider spellings that do not contain the configured name.
        aliases = {
            "technology": "it", "information technology": "it", "software": "it",
            "financial services": "bank", "banks": "bank", "healthcare": "pharma",
            "consumer defensive": "fmcg", "basic materials": "metal",
            "energy": "energy", "utilities": "energy",
        }
        for needle, key in aliases.items():
            if needle in lowered:
                return key
        return None

    def _market_context(self, sector_name: Optional[str]) -> Tuple[MarketContext, Optional[str]]:
        """Phase 2's overview flattened into MarketContext."""
        try:
            overview = self.market.build_overview(include_breadth=True)
        except RateLimited as exc:
            return MarketContext(unavailable_reason=f"rate limited: {exc}"), str(exc)
        except DataUnavailable as exc:
            return MarketContext(unavailable_reason=str(exc)), str(exc)
        except Exception as exc:  # noqa: BLE001 - the market must not sink a decision
            logger.warning("Market overview failed: %s", exc)
            return MarketContext(unavailable_reason=f"{type(exc).__name__}: {exc}"), str(exc)

        regime = overview.regime
        context = MarketContext(
            regime=regime.classification,
            regime_label=regime.label,
            regime_score=regime.score,
            regime_confidence=regime.confidence,
            posture=regime.posture,
            posture_detail=regime.posture_detail,
            volatility_override=regime.volatility_override,
            limitations=list(regime.limitations),
        )
        if regime.classification == "unavailable":
            context.unavailable_reason = "the regime engine could not score the market"

        benchmark = next((i for i in overview.indices if i.available), None)
        if benchmark is not None:
            context.benchmark_name = benchmark.name
            context.benchmark_change_pct = benchmark.change_pct
            context.as_of = benchmark.as_of

        breadth = overview.breadth
        context.breadth_advancing_pct = (
            round(breadth.advancing / breadth.universe_size * 100.0, 2)
            if breadth.advancing is not None and breadth.universe_size
            else None
        )
        context.breadth_above_ema50_pct = breadth.pct_above_ema.get("50")
        context.breadth_source = breadth.universe_name

        volatility = overview.volatility
        context.volatility_state = volatility.classification
        context.volatility_percentile = volatility.percentile

        key = self._sector_for(sector_name)
        if key is not None:
            sector = next((s for s in overview.sectors.sectors if s.key == key), None)
            if sector is not None and sector.available:
                context.sector_key = sector.key
                context.sector_name = sector.name
                context.sector_rotation = sector.rotation
                context.sector_rank = sector.rank
                context.sector_count = len(overview.sectors.sectors)
                context.sector_relative_strength_1m = sector.relative_strength.get("1m")
        return context, None

    @staticmethod
    def _liquidity(report) -> LiquidityContext:
        """20-day average traded value, from the candles already fetched."""
        if report is None or not report.candles:
            return LiquidityContext(
                unavailable_reason="no candles were available to measure traded value"
            )
        window = [b for b in report.candles[-20:] if b.volume is not None]
        if not window:
            return LiquidityContext(
                unavailable_reason="the provider returned no volume for the last 20 sessions"
            )
        values = [b.close * b.volume for b in window]
        volumes = [b.volume for b in window if b.volume is not None]
        return LiquidityContext(
            avg_traded_value_20d=round(sum(values) / len(values), 0),
            avg_volume_20d=round(sum(volumes) / len(volumes), 0) if volumes else None,
        )

    # -- gathering ------------------------------------------------------------
    def gather(
        self,
        symbol: str,
        preferences: Optional[UserPreferences] = None,
        refresh: bool = False,
        today: Optional[date] = None,
    ) -> DecisionInputs:
        """Assemble every input for one symbol, recording per-section failures."""
        wanted = self.yahoo_symbol(symbol)
        preferences = (preferences or UserPreferences()).normalised()
        key = f"decision:inputs:{wanted}"
        if refresh:
            market_cache.invalidate(key)
        else:
            cached = market_cache.get(key)
            if cached is not None:
                cached.preferences = preferences
                return cached

        errors: Dict[str, str] = {}

        technical = None
        try:
            technical = self.technical.analyze_stock(symbol, today=today)
        except RateLimited as exc:
            errors["technical"] = f"rate limited: {exc}"
        except (DataUnavailable, ValueError) as exc:
            errors["technical"] = str(exc)

        profile = None
        fundamental: Optional[FundamentalView] = None
        try:
            bundle = self.fundamental.bundle_for_research(symbol, refresh)
            profile = bundle.profile
            statements = bundle.annual
            if statements is not None and statements.ok:
                from app.fundamentals.metrics import growth_metrics, period_metrics
                from app.fundamentals.quality import assess_quality
                from app.fundamentals.redflags import detect_red_flags
                from app.fundamentals.trends import analyse_trends
                from app.fundamentals.valuation import assess_valuation

                trends = analyse_trends(statements)
                fundamental = fundamental_view(
                    assess_quality(wanted, statements, trends),
                    metrics=period_metrics(statements.latest),
                    growth=growth_metrics(statements),
                    valuation=assess_valuation(wanted, bundle.valuation, statements),
                    red_flags=detect_red_flags(wanted, statements, trends),
                )
            else:
                reason = (
                    (statements.unavailable_reason if statements else None)
                    or bundle.errors.get("statements")
                    or "no annual statements were retrieved"
                )
                fundamental = FundamentalView(unavailable_reason=reason)
                errors["fundamentals"] = reason
        except RateLimited as exc:
            errors["fundamentals"] = f"rate limited: {exc}"
            fundamental = FundamentalView(unavailable_reason=errors["fundamentals"])
        except DataUnavailable as exc:
            errors["fundamentals"] = str(exc)
            fundamental = FundamentalView(unavailable_reason=str(exc))

        events = None
        try:
            events = self.news.get_upcoming_events(symbol, refresh=refresh)
        except (RateLimited, DataUnavailable) as exc:
            errors["events"] = str(exc)

        news: Optional[NewsView] = None
        try:
            price_history = (
                [(b.day, b.close) for b in technical.candles] if technical else []
            )
            grouped, fetched = self.news.analyze_news_impact(
                symbol=symbol,
                company_name=profile.name if profile else None,
                market_cap=profile.market_cap if profile else None,
                annual_revenue=None,
                price_history=price_history,
                sector=profile.sector if profile else None,
                refresh=refresh,
            )
            news = news_view(
                grouped, events, article_count=len(fetched.articles) if fetched else 0,
                unavailable_reason=fetched.unavailable_reason if fetched else None,
            )
        except (RateLimited, DataUnavailable) as exc:
            errors["news"] = str(exc)
            news = NewsView(unavailable_reason=str(exc))

        market, market_error = self._market_context(profile.sector if profile else None)
        if market_error:
            errors["market"] = market_error

        inputs = DecisionInputs(
            symbol=wanted,
            name=profile.name if profile else (technical.name if technical else None),
            exchange=(profile.exchange if profile and profile.exchange else "NSE"),
            sector=profile.sector if profile else None,
            technical=technical,
            fundamental=fundamental,
            news=news,
            events=events,
            market=market,
            liquidity=self._liquidity(technical),
            preferences=preferences,
            errors=errors,
        )
        market_cache.set(key, inputs, INPUTS_CACHE_TTL)
        return inputs

    # -- the named agent tools ------------------------------------------------
    def fuse_signals(self, symbol: str, **kw) -> FusionResult:
        return fuse_signals(self.gather(symbol, **kw))

    def classify_trade_setup(self, symbol: str, **kw) -> SetupClassification:
        return classify_setups(self.gather(symbol, **kw))

    def evaluate_opportunity(self, symbol: str, **kw) -> OpportunityEvaluation:
        inputs = self.gather(symbol, **kw)
        today = kw.get("today")
        return evaluate_opportunity(
            inputs, fuse_signals(inputs), classify_setups(inputs),
            evaluate_safety(inputs, today=today),
        )

    def generate_trade_levels(
        self, symbol: str, setup_key: Optional[str] = None, **kw
    ) -> TradeLevelPlan:
        inputs = self.gather(symbol, **kw)
        classification = classify_setups(inputs)
        setup = classification.primary
        if setup_key is not None:
            setup = next((s for s in classification.setups if s.key == setup_key), None)
            if setup is None:
                plan = TradeLevelPlan(setup_key=setup_key)
                plan.refused_because.append(
                    f"No '{setup_key}' setup was identified on this chart, so no levels can "
                    f"be derived for it. Identified: "
                    + (", ".join(s.key for s in classification.setups) or "none")
                )
                return plan
        return generate_levels(inputs, setup)

    def calculate_risk_reward(
        self,
        entry_low: Optional[float],
        entry_high: Optional[float],
        stop_loss: Optional[float],
        target1: Optional[float],
        target2: Optional[float] = None,
        direction: str = "long",
        risk_preference: str = "moderate",
    ) -> RiskReward:
        """Exposed directly so a caller can price its own levels. No fetching."""
        return calculate_risk_reward(
            entry_low, entry_high, stop_loss, target1, target2,
            direction=direction, risk_preference=risk_preference,
        )

    def generate_trade_scenarios(
        self,
        symbol: str,
        capital: Optional[float],
        max_acceptable_loss: Optional[float] = None,
        **kw,
    ) -> BudgetScenario:
        plan = self.generate_trade_levels(symbol, **kw)
        return generate_scenarios(
            self.yahoo_symbol(symbol), plan.risk_reward, capital, max_acceptable_loss
        )

    def challenge_trade_setup(self, symbol: str, **kw) -> CriticReport:
        inputs = self.gather(symbol, **kw)
        today = kw.get("today")
        classification = classify_setups(inputs)
        plan = generate_levels(inputs, classification.primary)
        return challenge_trade(
            inputs, classification.primary, plan, evaluate_safety(inputs, today=today)
        )

    def check_safety(self, symbol: str, **kw) -> SafetyReport:
        return evaluate_safety(self.gather(symbol, **kw), today=kw.get("today"))

    def make_trade_decision(self, symbol: str, **kw) -> TradeDecision:
        return self._evaluate(symbol, **kw)[-1]

    def _evaluate(self, symbol: str, preferences=None, refresh=False, today=None):
        """Run the whole pipeline once and return every intermediate result."""
        inputs = self.gather(symbol, preferences=preferences, refresh=refresh, today=today)
        fusion = fuse_signals(inputs)
        classification = classify_setups(inputs)
        levels = generate_levels(inputs, classification.primary)
        safety = evaluate_safety(inputs, today=today)
        opportunity = evaluate_opportunity(inputs, fusion, classification, safety)
        critic = challenge_trade(inputs, classification.primary, levels, safety)
        decision = make_decision(
            inputs, fusion, classification, levels, opportunity, critic, safety
        )
        return inputs, fusion, classification, levels, safety, opportunity, critic, decision

    def generate_trade_plan(
        self,
        symbol: str,
        preferences: Optional[UserPreferences] = None,
        refresh: bool = False,
        use_ai: Optional[bool] = None,
        today: Optional[date] = None,
    ) -> TradePlan:
        """The full plan. One pipeline run, then optional model narration."""
        (
            inputs, fusion, classification, levels, safety, opportunity, critic, decision
        ) = self._evaluate(symbol, preferences=preferences, refresh=refresh, today=today)

        scenario = generate_scenarios(
            inputs.symbol, levels.risk_reward,
            inputs.preferences.capital, inputs.preferences.max_acceptable_loss,
        )
        reasoning = deterministic_reasoning(
            inputs, fusion, classification, levels, opportunity, critic, decision, safety
        )

        ai_status = "AI interpretation was not requested; the explanations are deterministic."
        ai_summary = None
        if use_ai and settings.ai_configured:
            context = grounding_context(
                inputs, fusion, classification, levels, opportunity, critic, decision, scenario
            )
            result = ai.interpret(inputs.symbol, context)
            ai_status = result.status or ai_status
            ai_summary = result.summary
            if result.used:
                reasoning["generated_by"] = "model narration of the measured figures"
        elif use_ai:
            ai_status = settings.ai_status_note

        return build_trade_plan(
            inputs, fusion, classification, levels, opportunity, critic, decision, safety,
            reasoning, scenario, ai_status=ai_status, ai_summary=ai_summary,
        )

    def compare_trade_candidates(
        self,
        symbols: Sequence[str],
        preferences: Optional[UserPreferences] = None,
        refresh: bool = False,
        today: Optional[date] = None,
    ) -> CandidateComparison:
        """Evaluate several symbols and rank them. May recommend none."""
        wanted = list(dict.fromkeys(self.yahoo_symbol(s) for s in symbols))[
            :MAX_COMPARISON_SYMBOLS
        ]
        preferences = (preferences or UserPreferences()).normalised()
        excluded = set(preferences.excluded_symbols)

        candidates: List[RankedCandidate] = []
        for symbol in wanted:
            if symbol.split(".")[0] in excluded or symbol in excluded:
                candidates.append(RankedCandidate(
                    symbol=symbol, error="excluded by the request's own exclusion list"
                ))
                continue
            try:
                (
                    inputs, fusion, classification, levels, safety, opportunity, critic, decision
                ) = self._evaluate(
                    symbol, preferences=preferences, refresh=refresh, today=today
                )
            except Exception as exc:  # noqa: BLE001 - one bad symbol must not sink the list
                logger.warning("Candidate %s failed: %s", symbol, exc)
                candidates.append(
                    RankedCandidate(symbol=symbol, error=f"{type(exc).__name__}: {exc}")
                )
                continue

            scenario = generate_scenarios(
                symbol, levels.risk_reward, preferences.capital,
                preferences.max_acceptable_loss,
            )
            setup = classification.primary
            rr = levels.risk_reward
            candidates.append(RankedCandidate(
                symbol=symbol,
                name=inputs.name,
                decision=decision.decision,
                opportunity_score=opportunity.score,
                fused_signal=fusion.score,
                setup=setup.name if setup else None,
                setup_status=setup.status if setup else None,
                setup_quality=setup.quality if setup else None,
                risk_reward=rr.risk_reward if rr and rr.valid else None,
                critic_verdict=critic.verdict,
                market_regime=inputs.market.regime,
                sector_rotation=inputs.market.sector_rotation,
                affordable=scenario.feasible if preferences.capital else None,
                shares_affordable=scenario.shares or None,
                capital_required=scenario.capital_used,
                conflicts=[c.headline for c in fusion.conflicts],
                blocking_reasons=list(decision.blocking_reasons),
            ))
        comparison = compare_candidates(candidates)
        if preferences.max_positions is not None:
            comparison.notes.append(
                f"A maximum of {preferences.max_positions} position(s) was stated. This phase "
                f"ranks candidates; allocating across them is Phase 7."
            )
        return comparison
