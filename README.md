# SwingPilot AI

**Scan smarter. Validate setups. Control risk.**

An AI-powered swing trading intelligence platform for Indian equities (NSE, with BSE
support where practical). SwingPilot AI helps a swing trader read market conditions,
find candidates, validate setups, size risk and review their own decisions.

> **Status: Phases 1–3 of 10 complete — Foundation, Market Intelligence, and the Stock Scanner.**
> The ten product modules are navigable, but only the foundation is built. Every
> unbuilt module says so on its own page. No market prices, P&L, signals or
> analytics are simulated anywhere in this repository.

---

## Contents

- [What is built](#what-is-built)
- [Market Intelligence (Phase 2)](#market-intelligence-phase-2)
- [Stock Scanner (Phase 3)](#stock-scanner-phase-3)
- [Technical Analysis Engine (Phase 4)](#technical-analysis-engine-phase-4)
- [Fundamental & News Intelligence (Phase 5)](#fundamental--news-intelligence-phase-5)
- [AI Trade Setup & Decision Engine (Phase 6)](#ai-trade-setup--decision-engine-phase-6)
- [Risk Management & Position Sizing Engine (Phase 7)](#risk-management--position-sizing-engine-phase-7)
- [Portfolio & Trade Management Engine (Phase 8)](#portfolio--trade-management-engine-phase-8)
- [Requirements](#requirements)
- [Setup](#setup)
- [Running the app](#running-the-app)
- [Verifying the installation](#verifying-the-installation)
- [Project structure](#project-structure)
- [Architecture decisions](#architecture-decisions)
- [Configuration reference](#configuration-reference)
- [Troubleshooting](#troubleshooting)
- [Roadmap](#roadmap)
- [Financial safety](#financial-safety)

---

## What is built

| Area | What exists |
|---|---|
| Frontend | React 18 + TypeScript + Vite, Tailwind, shadcn-style in-repo components, Sage & Ivory design system |
| Backend | FastAPI app with versioned `/api/v1` router, CORS, OpenAPI docs at `/docs` |
| Database | SQLAlchemy 2.0 models, PostgreSQL via psycopg 3, Alembic migrations, live connectivity verification |
| Shell | Collapsible sidebar covering all 10 modules, responsive mobile drawer, top bar with live API/DB status |
| Theme | Sage & Ivory light theme, validated palette, WCAG AA text throughout |
| States | Reusable loading, error, empty and "phase not implemented" components |
| Config | Environment-variable configuration with validation; no secrets in code or in the browser bundle |
| Market Intelligence | Index monitor, trend engine, breadth, sector rotation, volatility, support/resistance, regime engine, daily briefing |
| Stock Scanner | Multi-universe management, watchlists, eligibility filters, six scan profiles, deterministic ranking, scan history |
| Technical Analysis | Data-quality gate, indicator library, six engines, swing setup detection, conditional trade levels, weighted technical score, stock comparison |
| Fundamental & News | Financial statements and metrics, multi-period trends, company quality score, red flags, valuation, categorised and deduplicated news with impact analysis, corporate events, combined technical+fundamental+news intelligence, full research report |
| Trade Decisions | Opportunity evaluation, ten-signal fusion with veto rules, setup classification across eight lifecycle states, conditional entry/stop/targets, deterministic risk/reward, an independent critic, six decision classes, budget and P&L scenarios, explainable candidate ranking |
| Risk Management | Configurable risk profiles, deterministic risk-per-trade and constraint-minimum position sizing, portfolio risk aggregation, exposure/concentration/correlation controls, capital allocation, daily/weekly loss limits, four-stage drawdown protection, gap/slippage/net-of-charges risk, hypothetical stress scenarios, and a five-verdict risk-adjusted validation that can override a Phase 6 strong candidate |
| Portfolio & Trade Management | Decimal capital accounting on an append-only ledger (the single source of truth), full position lifecycle with validated state transitions, weighted-average-cost entries/adds and partial/full exits with statutory charges, stop/target history, live valuation with honest staleness, performance analytics over closed trades, trade journal, reconciliation and integrity checks, and portfolio context for the future agent |
| Tests | 838 backend tests (pytest) and 111 frontend tests (vitest) |

---

## Market Intelligence (Phase 2)

### Data source

| | |
|---|---|
| Provider | Yahoo Finance, via the `yfinance` package |
| Cost | Free. No API key, no account, no subscription |
| Authentication | None |
| Timeliness | **Delayed / end-of-day for NSE indices. Never real time.** |
| History | Multi-year daily bars, enough for EMA 200 and 52-week calculations |
| Reliability | Unofficial endpoint with no uptime guarantee. Heavy use raises `YFRateLimitError` |
| Rate limits | Not published. Mitigated by batching symbols into one request and caching |

`GET /api/v1/market/sources` returns this live, including which symbols are verified.

**What this source cannot provide**, and is therefore not shown anywhere:

- Real-time or intraday quotes
- An official NSE advance/decline feed — breadth is *computed* from constituents
- News, events or corporate actions — the briefing never explains *why* the market moved
- Derivatives or option chain data

### How breadth is produced

No free provider publishes Indian breadth. The engine downloads daily bars for the
NIFTY 100 constituents and calculates advancing/declining counts, the percentage above
EMA 20/50/200, and new 52-week highs and lows. The constituent list comes from NSE's
public index CSV when reachable and falls back to a checked-in snapshot otherwise; which
one was used, and how many symbols actually returned data, appear in the response.

### Regime scoring

Four weighted components, each scored in −1…+1:

| Component | Weight |
|---|---|
| Daily index trend | 30% |
| Weekly index trend | 25% |
| Market breadth | 25% |
| Sector participation | 20% |

The weighted mean maps to a band (Strong Bull → Strong Bear). Components with no data are
dropped and the rest renormalised, so missing inputs lower the reported **confidence**
rather than silently scoring zero. When volatility sits at or above the 85th percentile of
its own one-year range, the regime becomes **High Volatility / Uncertain** regardless of
direction — volatility is not direction.

A separate swing-trading posture (AGGRESSIVE / SELECTIVE / DEFENSIVE / NO CLEAR EDGE) is
derived from the regime and confidence. **It is a stance, not a buy or sell signal.**

All weights and thresholds live in `backend/app/core/market_config.py` and are meant to be
tuned. They are judgement, not fitted to historical outcomes.

### Endpoints

| Route | Returns |
|---|---|
| `GET /api/v1/market/overview` | Everything below in one payload (`?breadth=false` to skip the heavy part) |
| `GET /api/v1/market/indices` | Index summaries with daily and weekly history |
| `GET /api/v1/market/regime` | Regime, components, weights, limitations |
| `GET /api/v1/market/briefing` | The daily briefing |
| `GET /api/v1/market/sources` | Provider capabilities and limits |
| `POST /api/v1/market/cache/clear` | Drop cached market data |

A failed provider returns 503, and a rate limit returns 429. Neither ever returns
placeholder numbers.

### Architecture note

`app/data/yahoo.py` is the only module that imports pandas or yfinance. It converts
DataFrames into plain `Bar` objects, so every analytical engine in `app/analysis/` is pure
Python — which is what lets them be unit-tested without a network or heavy dependencies.

---

## Stock Scanner (Phase 3)

A deterministic stock-discovery engine. It takes a structured request and returns a
structured result, with no dependency on the UI or on any model — which is what makes it
callable as a tool by a future orchestrator.

### Universes that can actually be populated

| Universe | Source | Status |
|---|---|---|
| NIFTY 50 / 100 / 200 / 500 | NSE public index CSV | Supported, refreshed on demand |
| Watchlists | Your own saved lists | Supported, requires PostgreSQL |
| F&O stocks | — | **Not offered.** NSE publishes no stable public CSV of F&O constituents |
| All NSE equities | — | **Not offered.** ~2,000 downloads per scan is far past the provider's rate limits |

If NSE is unreachable the backend falls back to a checked-in NIFTY 50 snapshot and says so
in the response (`is_fallback`), rather than silently scanning a different universe.

### Eligibility filters

Minimum price, optional maximum price, minimum average volume, minimum average traded
value, minimum history, data freshness, ATR limits and a penny-stock exclusion — all
configurable per scan. **Every rejected stock carries a code and a sentence** (for example
`insufficient_liquidity`, `stale_data`, `excessive_volatility`), and nothing is dropped
silently. Bid/ask spread filters are deliberately absent: the provider exposes no quote
data, and inventing it would be worse than omitting it.

### Scan profiles

| Profile | Looks for | Guard against the obvious mistake |
|---|---|---|
| Momentum Breakout | Uptrend, pressing resistance, volume expansion, relative strength | A rise alone is not a breakout — resistance proximity *and* volume *and* RS must agree |
| Trend Continuation / Pullback | Uptrend, 2–12% pullback, holding above EMA50 | A pullback only counts while the larger uptrend is intact |
| Relative Strength Leaders | Outperformance over both a week and a month | Measured against the benchmark index only |
| Volume Expansion | Volume ≥ 2× average with price confirmation | Volume alone is not a signal |
| Low-Risk Swing | Liquidity, structure, ATR ≤ 3%, a nearby invalidation level | Low volatility alone does not make a stock low-risk |
| Custom | Any combination of supported criteria | Unsupported filters are not shown as dead controls |

### Ranking

Up to eight components — trend strength, relative strength, momentum, volume confirmation,
price structure, liquidity, breakout proximity, volatility suitability — each normalised to
0–1, weighted per profile, and scaled to 0–100. Components with no data are dropped and the
remaining weights renormalised; a **data-quality factor** then reduces the score so a
thinly-evidenced stock cannot outrank a fully-evidenced one. Every component reports its
weight, value and point contribution.

**The score is a screening rank, never a probability.** 82 does not mean an 82% chance of
profit, and the API repeats that in every response.

### Endpoints

| Route | Purpose |
|---|---|
| `GET /api/v1/universe` | Universes available, and which are not, with reasons |
| `GET /api/v1/universe/{key}` | Constituents with company names |
| `GET /api/v1/universe/search?q=` | Search by symbol or company name |
| `GET/POST/DELETE /api/v1/universe/watchlists…` | Manage watchlists and their symbols |
| `GET/POST /api/v1/universe/marks…` | Mark candidates interested / watch / rejected |
| `GET /api/v1/scanner/profiles` | Profiles with criteria and weights |
| `GET /api/v1/scanner/custom-criteria` | Criteria the custom profile supports |
| `POST /api/v1/scanner/scan` | Run a scan (the agent-callable entry point) |
| `GET /api/v1/scanner/history[/{id}]` | Saved scans and their results |
| `GET /api/v1/scanner/score-method` | How the score is produced |

### Calling it from an agent

```http
POST /api/v1/scanner/scan
{"universe": "nifty100", "profile": "relative_strength", "limit": 10,
 "eligibility": {"min_price": 50, "max_atr_pct": 6}}
```

The response carries ranked candidates with per-component scores, the criteria each one
met, full metrics, and the rejection reason for every stock that did not qualify — enough
for an agent to explain or challenge any result without re-deriving it. A scan that lost
data reports `status: "partial"`, never `completed`.

---

## Technical Analysis Engine (Phase 4)

Every engine in `app/technical/` is pure Python operating on a list of OHLCV bars. No
pandas, no numpy, no yfinance — those live only in `app/data/yahoo.py`. The consequence
is that the whole analytical core is unit-testable without a network or a heavy
dependency tree, and the same functions can be called by a future agent, by the API, or
by a test with identical results.

### Data quality comes first

`app/analysis/quality.py` runs before any indicator. It drops bars with NaN, infinite,
zero or negative prices, drops candles that contradict themselves (high below low, close
outside the high-low range), removes duplicate sessions, sorts chronologically, and
**reports gaps rather than synthesising candles to fill them**. It flags stale history
and single-session moves above 35% as a possible unadjusted corporate action. The result
is a status of `ok`, `degraded`, `insufficient` or `unusable` plus an explicit
`cannot_calculate` list, and every downstream engine respects it. A chart with 30 bars
does not get a 200-day moving average with a plausible-looking number; it gets
"insufficient history".

### Indicators

`app/analysis/indicators.py` holds the shared primitives, all computed with the standard
definitions: EMA, SMA, RSI and ATR with Wilder's smoothing, MACD (12/26/9), Bollinger
Bands (20/2) and bandwidth, ADX, ROC, true range, historical volatility, percentile
rank, relative volume, gap and daily-range percentages, slope and distance helpers.
Series variants (`ema_series`, `rsi_series`, `atr_series`, `bandwidth_series`) exist so
that the frontend can draw a line rather than a single value.

### The six engines

| Engine | File | What it reports |
|---|---|---|
| Trend | `technical/trend.py` | Direction and maturity from moving-average structure, slope and ADX |
| Momentum | `technical/momentum.py` | RSI state, MACD posture, ROC, divergence candidates |
| Volume | `technical/volume.py` | Relative volume, accumulation/distribution bias, confirmation of price moves |
| Structure | `technical/structure.py` | Swing pivots, higher-highs/lower-lows sequencing, consolidation detection |
| Support & resistance | `technical/sr.py` | ATR-clustered zones from fractal pivots, with touch counts and distance |
| Volatility | `technical/volatility.py` | ATR percentage, Bollinger bandwidth regime, squeeze and expansion states |

Each engine returns its own evidence — the values it used and the reason for its verdict
— so nothing in the output is an unexplained label.

### Swing setup detection

`technical/setups.py` evaluates named setups (breakout, pullback, reversal,
consolidation) against explicit thresholds: a 0.3% break margin, 1.5× volume for a valid
breakout, a 2–12% pullback band, and a 6% extension cut-off. When no setup qualifies it
returns **`NO VALID SETUP` with the specific reason each candidate failed**, not the
least-bad option. Degraded data zeroes every valid setup rather than lowering the bar.

### Conditional trade levels

`technical/trade_levels.py` derives entry, stop and target from chart structure, and
refuses to produce a plan at all when any of these hold: the setup is invalid, the setup
is a consolidation with no direction, data quality is degraded, ATR is unavailable, no
structural stop exists, the stop is above the entry, the stop sits more than 12% away,
no technical target exists, or the reward-to-risk ratio is below 1.5. Every plan carries:

> Hypothetical conditional technical levels derived from chart structure. Not advice, not
> a prediction, and not a position size.

### Technical score

`technical/scoring.py` combines the engines with fixed, published weights. Two
deliberate deviations from the originally proposed framework are documented in the file:

| Component | Weight | |
|---|---|---|
| Trend | 25 | |
| Momentum | 20 | |
| Structure | **15** | reduced from 20 — the trend engine already consumes structure, so a full weight double-counts it |
| Volume | 15 | |
| Relative strength | 15 | |
| Volatility | 10 | |
| Data quality | **multiplier** | not a component — awarding points for *having* data would let a thin chart out-score a well-evidenced one |

Missing components are excluded and the remaining weights renormalised, so a score is
always out of the evidence that actually exists. **The score is a screening score, not a
probability of profit.** A score of 82 does not mean an 82% chance of a winning trade.

### Endpoints

```
GET  /api/v1/technical/{symbol}                    full analysis
GET  /api/v1/technical/{symbol}/trend
GET  /api/v1/technical/{symbol}/momentum
GET  /api/v1/technical/{symbol}/volume
GET  /api/v1/technical/{symbol}/levels             support & resistance
GET  /api/v1/technical/{symbol}/structure
GET  /api/v1/technical/{symbol}/volatility
GET  /api/v1/technical/{symbol}/setups
GET  /api/v1/technical/{symbol}/trade-levels
GET  /api/v1/technical/{symbol}/score
GET  /api/v1/technical/{symbol}/report
GET  /api/v1/technical/compare?symbols=A,B,C
```

All accept `timeframe=daily|weekly`. Intraday timeframes are **refused with a stated
reason** rather than silently resampled from daily bars.

### Calling it from an agent

`app/services/technical_service.py` exposes fourteen named, side-effect-free functions —
`analyze_stock`, `get_trend`, `get_momentum`, `get_volume_analysis`,
`get_support_resistance`, `get_price_structure`, `get_volatility`,
`detect_swing_setups`, `evaluate_breakout`, `evaluate_pullback`,
`calculate_technical_levels`, `get_technical_score`, `compare_stocks`,
`get_full_technical_report` — each returning structured data with its own reasoning
attached, so an agent can quote the evidence instead of inventing it.

### Frontend

`routes/TechnicalAnalysis.tsx` is a dependency-free workspace: symbol search, a
daily/weekly toggle, a price header carrying the technical score, a hand-drawn SVG
candlestick chart with EMA overlays, a volume strip, support/resistance bands and a
hover crosshair, RSI and MACD panels, setup cards, expandable sections for each engine's
evidence, and a dedicated card listing everything that **could not** be calculated and
why.

---

## Fundamental & News Intelligence (Phase 5)

Three new pure-Python packages — `app/fundamentals/`, `app/news/`, `app/research/` — plus
a provider-neutral type layer in `app/data/fundamentals_base.py`. The architectural rule
from earlier phases still holds: only `app/data/yahoo.py` and
`app/data/yahoo_fundamentals.py` import pandas or yfinance, so every engine here is unit
testable without a network.

### What this source can and cannot give you

This matters more than any feature list, because a gap that is not stated reads as a fact
about the company.

| Asked for | Status |
|---|---|
| Revenue, profit, EPS, operating profit, margins, ROE, debt, cash, operating & free cash flow, interest coverage | **Retrieved** from the provider's statements |
| ROCE | **Computed** from EBIT ÷ capital employed and labelled as computed, never as reported |
| EBITDA, institutional holdings | Retrieved **where the provider returns them**; absent otherwise, with the reason |
| **Promoter holding and promoter-holding change** | **Not available.** It is an NSE/BSE shareholding-pattern disclosure with no free structured source. The provider's "insiders %" is a different, US-defined category, so substituting it would misreport the number. The red-flag engine lists this as a check that cannot run — on every single report |
| Board meetings, bonus issues, rights issues | **Not available** as dated events — exchange corporate-action filings only |
| Mergers, acquisitions, large orders, regulatory actions | Surfaced **through news**, not as dated calendar events |
| NSE / BSE announcement feeds | **Not used.** Neither exchange publishes a sanctioned public API, and automated access to the endpoints their websites use is restricted by their terms |
| Broker / analyst research | **Not used.** Paid licensing only; no subscription has been bought |

Two hard provider limits shape everything downstream: Yahoo returns **at most 4 annual and
5 quarterly periods** whatever range is requested, and its **ticker news is locale
dependent** — it serves none for some regions. An empty news result is therefore reported
as "nothing was retrieved", never as a quiet week.

### Fundamental analysis

`app/fundamentals/metrics.py` holds the arithmetic, and it refuses rather than guesses:

- A zero or missing denominator produces no value — never an infinity, never a `0.0` that
  reads like a measurement.
- Percentage growth from a zero or loss-making base is **not** reported as a percentage.
  "Profit grew 400%" from a loss is arithmetic, not information; the direction is reported
  instead.
- Negative shareholder equity blocks ROE and debt-to-equity, which are arithmetically
  computable but meaningless, and says so.
- A ratio whose inputs come from different reporting periods is not computed at all.
- Quarterly growth compares **year-on-year**, not sequentially, because sequential
  quarters are seasonal.

`trends.py` reads direction across every available period: revenue, profit, margins,
returns on capital, debt, cash conversion, earnings consistency, profit growth
unsupported by cash flow, and period-to-period swings above 25%. One period produces
`unknown`, not a trend.

### Company quality score

| Component | Weight |
|---|---|
| Profitability | 20 |
| Growth | 20 |
| Financial stability | 20 |
| Capital efficiency | 15 |
| Cash-flow quality | 15 |
| Earnings consistency | 10 |

Every component carries its weight, its signals, and the figure behind each signal.
Components with no inputs are excluded and the rest renormalised, and the coverage
actually measured is reported alongside the score. **It is a screening score, not a
probability of profit.**

One correction made during Phase 5 verification: earnings consistency used to call any
series with large period-to-period swings "volatile", which scored a company whose profit
rose every single year at 35/100 — marking a compounder down for compounding. Direction is
now read first: one-directional moves are consistent (and the swing size is still stated);
`volatile` is reserved for a series that changes direction.

### Financial red flags

High or rapidly rising debt, weak interest coverage, negative operating cash flow, weak
cash conversion, declining revenue or profit, margin deterioration, poor ROE/ROCE, profit
growth without cash support, and major profit variations. Each flag carries severity
(HIGH/MEDIUM/LOW), the supporting metrics, the period, an explanation and a confidence.

The checks that **could not run** are reported as prominently as the flags, because an
empty flag list on a half-retrieved statement set is the most misleading output this engine
could produce. "No flags" never means "clean company" here.

### Valuation

P/E, P/B, EV/EBITDA, PEG (only with a measured growth rate), market-cap band, a
peer-median comparison, and a historical sample. Four rules it holds:

- Negative earnings make the P/E **meaningless**, reported as such rather than as a large
  number.
- A low multiple is explicitly **not** treated as a reason to buy.
- A peer median needs at least three peers; below that it reports how many it had and
  draws no conclusion.
- The historical sample states that four year-end snapshots are not a valuation band.

### News intelligence

Sixteen categories (earnings, revenue/profit, orders, expansion, M&A, fundraising, debt,
management, promoter, regulatory, legal, governance, product, sector, macro, other), and a
headline matching none of them lands in `other` with low confidence rather than being
forced into the nearest bucket.

Analysis is contextual, not keyword polarity:

- An order is measured against the company's **own revenue** and annualised over its
  stated execution period, so the same figure is material for a mid-cap and immaterial for
  a large one.
- A dollar figure is **not** silently converted into rupees.
- An adverse order being **quashed, set aside or withdrawn** reads positive. (Matching
  "penalty" alone reported a court win against a regulator as bad news; fixed in Phase 5.)
- The move since publication is **measured** from real closes, or reported as not
  measured — never assumed.
- An unverified report cannot carry high impact or high confidence, and the source tier
  travels with every item: exchange filing, company announcement, established outlet,
  aggregator, unverified.

Deduplication groups articles into events: one order win carried by five outlets is **one
catalyst**, and every outlet is still named in the group's attribution. Several
independent outlets count as corroboration; one outlet repeating itself does not.

### Corporate events

Earnings dates, dividends, ex-dividends and splits, each with importance, timing, a
potential catalyst and a potential risk. Undated events are shown as undated rather than
placed at today, and the event types that cannot be sourced are listed on every response.

### Combined intelligence and the research report

`research/combined.py` holds the technical, fundamental and news views side by side and
reports **where they contradict each other** — a bullish chart on a deteriorating balance
sheet, a valid setup on a company carrying high-severity flags, a setup running into
results — rather than averaging them into a single number. It deliberately issues **no
buy, sell or hold verdict**; that is Phase 6, and producing one here would be a
recommendation with none of the risk machinery behind it.

`research/report.py` assembles the full report: company overview, fundamental, technical
and news summaries, quality, red flags, valuation, events, holdings, a risk register split
by kind, a data-quality verdict naming every source and its freshness, and a conclusion
listing strengths, weaknesses, risks, catalysts, what needs further investigation and what
is missing.

### AI interpretation — off by default

Deterministic code does every calculation, ratio, growth rate, score, threshold,
validation, comparison and duplicate decision. None of it is in a prompt. A model, when
the operator enables one, does nothing but write the interpretation in plain language.
Three constraints are enforced in code rather than requested in the prompt:

- **Disabled by default.** With `AI_INTERPRETATION_ENABLED` off, or a key or model absent,
  no request is made and the deterministic narrative is used. Nothing here can bill the
  operator without their decision.
- **Grounded only.** The prompt carries the measured figures and forbids adding any
  metric, news item, announcement, valuation figure, earnings expectation or event that is
  not in the input — and forbids a recommendation, a price target or a probability.
- **Fail open, never fail silent.** A timeout or error leaves the deterministic text in
  place and says so; a failed call is never presented as an absence of findings.

The API key is read from the environment only. It is never logged, never returned in a
response and never sent to the browser.

### Endpoints

```
GET  /api/v1/fundamentals/providers              provider health and declared gaps
GET  /api/v1/fundamentals/profile/{symbol}
GET  /api/v1/fundamentals/statements/{symbol}    ?kind=annual|quarterly|trailing
GET  /api/v1/fundamentals/metrics/{symbol}
GET  /api/v1/fundamentals/trends/{symbol}
GET  /api/v1/fundamentals/quality/{symbol}
GET  /api/v1/fundamentals/red-flags/{symbol}
GET  /api/v1/fundamentals/valuation/{symbol}     ?peers=A,B,C
GET  /api/v1/fundamentals/compare?symbols=A,B
GET  /api/v1/news/sectors
GET  /api/v1/news/company/{symbol}               ?limit=1..50
GET  /api/v1/news/sector/{sector_key}
GET  /api/v1/news/events/{symbol}
GET  /api/v1/research/combined/{symbol}
GET  /api/v1/research/report/{symbol}
GET  /api/v1/research/ai-status
```

A provider outage is a **503 with the reason**; a rate limit is a **429** and returns no
analysis rather than one built on partial data.

### Frontend

`routes/Research.tsx` is a six-tab workspace — Overview, Financials, Valuation, News &
events, Combined, Sources — reached from the Fundamental & News sidebar item. Each tab is
fetched as a separate request, so one failing section never blanks the others, and each
failure states its own reason in place of the data. The charts are hand-drawn SVG with two
rules that matter for financial series: a missing period leaves a **gap** rather than a
zero-height bar, and negative values get their own band below a visible zero line.

---

## AI Trade Setup & Decision Engine (Phase 6)

`app/decision/` holds twelve pure-Python modules that turn the output of Phases 2-5 into a
trade decision. Nothing in the package imports pandas, numpy, yfinance, pydantic, FastAPI
or SQLAlchemy — the service layer fetches and the engines decide, which is what lets the
whole decision surface be tested against constructed scenarios and called directly by a
future Orchestrator.

### What it does, and what it refuses to do

The engine is built to say no. It can return `NO_TRADE` or `REJECTED` on every path, no
rule forces a trade, and the suite asserts that. What it never does: place an order,
promise a profit, present a scenario as a forecast, or let a model do arithmetic.

### Signal fusion methodology

Ten signals — technical trend 20, momentum 12, structure 10, volume 10, relative strength
8, market regime 15, sector 7, fundamental quality 10, news 5, event risk 3 — are read
from Phases 2-5, each reduced to a direction (−1..+1), a strength and a confidence, and
combined by rules rather than by averaging:

1. **Weighted by role.** The chart decides whether there is a setup; the fundamentals
   decide whether it deserves to be held through one. They are not interchangeable.
2. **A missing signal is dropped and the rest renormalised** — never scored zero, because
   "unknown" is not "neutral". Coverage is reported so a thin consensus can be discounted.
3. **Confidence multiplies a contribution; it never flips a direction.**
4. **Named veto rules override the arithmetic** where a combination means something other
   than its average: a breakout on sub-1.5× volume is not a breakout, a strong bear regime
   rejects a new long outright, high-severity red flags under a bullish chart downgrade it,
   and a high-impact event within three sessions rejects the entry.
5. **Conflicts are reported, not resolved.** Each one damps the score by a documented
   factor and travels to the decision engine and the critic.

The result is a weight of evidence on −100..+100. It is not a probability of profit.

### Setup classification

Phase 4 owns detection of breakout, pullback, continuation and consolidation; Phase 6 maps
its statuses onto an eight-state lifecycle — `FORMING`, `DEVELOPING`, `APPROACHING_TRIGGER`,
`TRIGGERED`, `CONFIRMED`, `FAILED`, `INVALIDATED`, `EXPIRED` — and adds seven more named
setups (breakout retest, momentum continuation, range breakout, consolidation breakout,
support bounce, reversal, relative-strength trade, high-volume breakout). Re-deriving the
first four here would let two engines disagree about one chart, so it reuses them.

A chart is allowed to match nothing, and that is a common answer. Degraded history
suppresses every setup, a long range-break is not offered inside a downtrend, and a
breakout the pattern detector called confirmed is downgraded to `TRIGGERED` when volume did
not participate.

### Entry, stop, targets and validation

Levels come from Phase 4 where it has them and are derived here from the same raw material
— real swing points, real support and resistance zones, ATR — where it does not. No level
is ever interpolated, rounded to a pleasant number, or produced from a risk multiple alone.
If the chart has no level, the plan is refused.

A plan is rejected when the setup is dead, the stop sits more than 12% away, no target has
a technical basis, price has already run more than 2% past the entry zone, price is already
at or below the stop, risk/reward is below the stated threshold, or the data is degraded.
Every entry is a condition — "consider entry only on a daily close above X with volume at
or above 1.5× its 20-day average" — never an instruction.

### Risk/reward

Deterministic, in Python, never in a prompt. An entry zone's headline ratio uses the zone
**midpoint**, which is the convention Phase 4 already publishes, and the ratio at the worst
realistic fill is reported beside it — on the clean fixture that is 2.60:1 against 1.08:1,
and the critic raises the gap as a concern. A stop on the wrong side of the entry, a target
on the wrong side, an inverted second target, a zero denominator or a non-positive price
all produce no number and a stated reason. Thresholds follow the stated risk preference:
2.0:1 for low, 1.5:1 for moderate, 1.2:1 for higher risk.

### Decision classification

| Decision | When |
|---|---|
| `STRONG_CANDIDATE` | Confirmed high-quality setup, validated plan clearing its threshold, critic PASS, no conflict, no veto, no blocking data issue, opportunity ≥ 65 |
| `CANDIDATE` | Validated plan clearing its threshold and opportunity ≥ 45, but weaker confirmation, a critic caution, a conflict or a data caveat |
| `WATCHLIST` | A real but still-developing setup whose levels do not validate yet |
| `WAIT_FOR_CONFIRMATION` | A validated plan whose named conditions are not satisfied |
| `NO_TRADE` | No setup, too little of the evidence base readable, or a plan the evidence does not justify taking |
| `REJECTED` | A specific unacceptable issue: stale data, illiquidity, an imminent event, a veto, or a critic FAIL |

**Missing data is `NO_TRADE`, not `REJECTED`.** "Nothing was analysed" and "this candidate
was examined and found wanting" are different answers, and the engine distinguishes them.

### The critic

Seventeen structured checks, run against the same retrieved data the bullish case was built
from, each able to produce a concrete failure scenario: overextension, resistance proximity,
weak break volume, hostile regime, extreme volatility, sector rotation, overlooked negative
news, an approaching event, a ratio that depends on the fill, a stop inside daily noise or
too far away, illiquidity, stale data, technical-versus-fundamental conflict, an already
invalidated setup, and false-breakout shape.

Independence is structural: the critic never sees the opportunity score or the decision, so
a high score cannot soften it and a `FAIL` can reject an otherwise strong-looking plan. The
checks that could **not** run are reported as prominently as the findings.

### Budget and scenarios

Share count, capital used, capital left unused, gross P&L at the stop and at each target,
estimated charges, and estimated net — kept in three separate columns, because a single
"profit" figure that quietly mixes them is the number a reader would act on.

Charges are built from published statutory rates for Indian delivery equity (STT, exchange
transaction, SEBI turnover, stamp duty, GST, DP charges) plus a configurable brokerage, and
are labelled estimates with the rates returned alongside. Slippage is a separate, stated
assumption. The engine leaves capital unused rather than rounding up the share count, and
it never shrinks a stop to make a trade fit. **Position sizing to a risk budget, portfolio
risk and allocation are Phase 7 and are deliberately absent.**

### Candidate ranking

Candidates are ordered by decision class first, then critic verdict, then opportunity, then
risk/reward, then affordability — so a stock with the best chart in the list ranks last if
its plan was refused. The comparison explains why one outranks another in those terms, and
if nothing reaches `CANDIDATE` it returns **NO TRADE** rather than promoting the least bad
option.

### The AI boundary

Unchanged from Phase 5 and enforced in code: deterministic engines produce every number,
level and verdict; a model, only if the operator enables one, narrates the measured figures
and nothing else. The prompt forbids adding any price, indicator, news item, event, level,
entry, stop, target or ratio that is not in the input, and forbids a recommendation, a price
target or a probability. The deterministic explanation is always produced, so the API never
depends on a model being configured.

### Endpoints

```
GET  /api/v1/decision/capabilities        decision classes, statuses, weights, methodology
GET  /api/v1/decision/signals/{symbol}    fused signals, agreements, conflicts, vetoes
GET  /api/v1/decision/setup/{symbol}      named setups with lifecycle status
GET  /api/v1/decision/opportunity/{symbol}
GET  /api/v1/decision/levels/{symbol}     ?setup_key=&risk_preference=
GET  /api/v1/decision/safety/{symbol}     the data-quality gate
GET  /api/v1/decision/critic/{symbol}
GET  /api/v1/decision/decide/{symbol}
GET  /api/v1/decision/scenarios/{symbol}  ?capital=&max_acceptable_loss=
POST /api/v1/decision/risk-reward         price your own levels; no fetching
POST /api/v1/decision/plan/{symbol}       the full structured trade plan
POST /api/v1/decision/compare             rank several candidates, or recommend none
```

A provider outage is a 503 with the reason; a rate limit is a 429 that returns no decision
rather than one built on partial data.

### Agent-callable tools

`app/services/decision_service.py` exposes `fuse_signals`, `classify_trade_setup`,
`evaluate_opportunity`, `generate_trade_levels`, `calculate_risk_reward`,
`generate_trade_scenarios`, `challenge_trade_setup`, `check_safety`, `make_trade_decision`,
`generate_trade_plan` and `compare_trade_candidates` — all side-effect-free, none dependent
on the frontend, each gathering its inputs with per-section failure reasons rather than
raising when one source is down.

### Frontend

`routes/TradeAnalysis.tsx` is a five-tab workspace reached from the AI Trade Research
sidebar item: Decision, Signals, Setups, Plan & risk, Critic. The decision word is the
largest thing on the page, with the reasoning underneath. Signals that could not be read
are drawn hatched rather than centred, so "unknown" never looks like "neutral"; a refused
plan shows its reasons instead of empty level boxes; and the budget table keeps gross,
estimated charges and estimated net apart.

---

## Risk Management & Position Sizing Engine (Phase 7)

Phase 7 is the discipline layer. Phase 6 decides whether a setup is *attractive*;
Phase 7 decides whether taking it is *permissible* given the account, and it has the
final word. A setup Phase 6 calls a `STRONG_CANDIDATE` can still be reduced, rejected
or blocked here, and nothing in this engine is a prediction or a promise of profit.

### Capital preservation over everything

Every number in this phase is computed by a deterministic backend function — no AI is
used for arithmetic. The engines live in `app/risk/` as pure Python (no FastAPI,
Pydantic, SQLAlchemy, pandas or yfinance), so the risk logic can be unit-tested in
isolation and cannot drift with a model or a data provider.

### Risk profiles

Four configurable profiles — `CONSERVATIVE`, `MODERATE`, `AGGRESSIVE` and `CUSTOM` —
set every policy: max risk per trade, max portfolio risk, minimum risk/reward, capital
deployment ceiling, position and per-sector counts, stock and sector exposure caps,
correlation limits, daily/weekly loss limits, drawdown thresholds, slippage and the
statutory charge model. Defaults are **policies, not universally optimal parameters**,
and editing one away from a preset marks the profile `CUSTOM`. Every profile is
validated before it is accepted.

### Position sizing is the lowest permissible quantity

For a proposal the engine computes a ceiling from each independent constraint — risk
per trade, available capital, remaining portfolio-risk budget, per-stock exposure,
per-sector exposure, liquidity (position vs average traded value) and event risk — and
takes the **minimum**. The binding constraint is named. A proposal that cannot be sized
to even one share is rejected with the reason, never forced.

### Portfolio, exposure and correlation

Open positions are aggregated into a single portfolio-risk figure without
double-counting. A position whose stop has already been breached is accounted as
realised **gap risk**, not as risk still sitting at the stop. Exposure is tracked per
stock and per sector; correlation uses a Pearson calculation that refuses to report a
coefficient on fewer than 30 observations and falls back to disclosed sector-proxy
groups when return series are unavailable — the limitation is stated, never papered over.

### Loss limits and drawdown protection

Daily and weekly realised losses are bucketed against configurable limits (ISO-week
boundaries, with the reset date shown); hitting a limit blocks new positions until it
resets. Drawdown from peak equity drives a four-stage state machine —
`NORMAL → CAUTION → REDUCED_RISK → TRADING_BLOCKED` — where `REDUCED_RISK` scales
position size by a configurable factor and `TRADING_BLOCKED` is a hard stop. With no
equity history the engine reports a flat state rather than inventing a recovery.

### Net-of-charges and stress

Risk is reported gross, then net of estimated slippage and the full Indian statutory
charge model reused from Phase 6, because the real loss at a stop is wider than
entry-minus-stop. A stop is **never assumed to fill at its level**: stress scenarios
(moderate slippage, gap-down through the stop, a severe move) and portfolio stress
(all stops hit, market shock, sector shock, a run of losses) show what a loss *would*
be under a stated adverse move — hypothetical calculations, clearly labelled, not
forecasts.

### The verdict

`evaluate_trade_risk` runs the full decision flow and returns one of five verdicts with
its reasons, checks and sizing:

| Verdict | Meaning |
|---|---|
| `APPROVED` | Permissible at the requested size. |
| `APPROVED_REDUCED_SIZE` | Permissible, but sized down by a binding constraint. |
| `WARNING` | Permissible, with risks worth noting. |
| `REJECTED` | Fails a trade-level rule (e.g. risk/reward below the floor). |
| `BLOCKED_BY_RISK_LIMIT` | A portfolio limit (risk budget, loss limit or drawdown block) forbids it outright. |

The Phase 6 decision is carried alongside the verdict so the override is visible: when
risk blocks a strong candidate, the block is the governing outcome and the strong call
is shown only as context.

### Endpoints

All under `/api/v1/risk`: `capabilities`, `profile` (GET/PUT), `portfolio`, `size`,
`assess` (and `assess/{symbol}` to risk-assess a live Phase 6 plan), `loss-limits`,
`drawdown`, `allocate`, `stress`. Persistence is best-effort — profiles, positions,
equity snapshots and assessments are stored when a database is configured (migration
`0004_risk`) and the API reports `persistence unavailable` rather than failing when it
is not.

### Frontend

A **Risk** module with four tabs — Assess a trade, Portfolio, Sizing calculator and Risk
profile. The verdict badge sits above the Phase 6 decision by design, so a
`BLOCKED_BY_RISK_LIMIT` reads as the governing result even when the setup was a strong
candidate.

### Scope boundary

Phase 7 sizes and validates a *proposed* trade. It does **not** place orders, monitor
live positions, trail stops or touch a broker — that is Phase 8 and beyond, and it never
happens without explicit authorisation.

---

## Portfolio & Trade Management Engine (Phase 8)

Phase 8 turns SwingPilot from a research tool into a system of record. It maintains
an accurate account of the trades you have actually taken and manages the lifecycle
of each one. It never places a broker order: every entry and exit is a record of a
decision you made.

### The ledger is the single source of truth

Every capital-changing event — deposit, withdrawal, trade entry, exit, charge or an
auditable adjustment — is one immutable row in a transaction ledger. Available cash
is the signed sum of those rows and nothing else moves money; portfolio values are
*derived* from the ledger plus open positions, never duplicated or computed in the
browser. Each row carries an idempotency key, so a double-submitted deposit or exit
cannot be recorded twice.

### Money is Decimal, not float

Cash accounting must balance to the paisa, so this is the one engine that uses
`Decimal` throughout and stores money as `Numeric(18,4)`. Like every other phase the
engine (`app/portfolio/`) is pure Python — no FastAPI, Pydantic, SQLAlchemy, pandas
or yfinance — so the accounting is unit-tested in isolation and cannot drift.

### Position lifecycle

A position is the weighted-average-cost record of one stock: a list of entry fills
and exit fills, the current and original stop and targets, and the trade's
provenance (recorded manually, or opened from a Phase 6 AI plan with the plan
preserved). The lifecycle — `PLANNED → OPEN → PARTIALLY_EXITED → TARGET_REACHED /
STOP_TRIGGERED → CLOSED` (with `CANCELLED` / `INVALIDATED`) — is a validated state
machine: a closed trade cannot be reopened or silently mutated, and every transition
is recorded with its reason.

### Entries, adds and exits

Opening records the trade and attaches the Phase 7 risk verdict as information (a
recommendation is never assumed to be a trade you took). **Adding** to a position
must pass the risk engine — averaging down is never silent. Exits are guarded against
overselling, negative quantity, duplicates, invalid prices and exiting a closed
position; a partial exit reduces the remaining quantity, realizes P&L on the exited
shares at weighted-average cost, and keeps the rest marked to market. Entry and exit
charges reuse the Phase 6 statutory model.

### Live valuation, honest about staleness

Open positions are marked with the existing market-data provider. A price that cannot
be fetched leaves the mark `None` — unrealized P&L stays unknown, never zero — and a
delayed or end-of-day price is flagged stale. Actual entry and exit prices are never
overwritten by a live mark.

### Analytics, journal, reconciliation and AI context

Performance (win rate, profit factor, streaks, averages, monthly P&L) is computed
from **closed trades only**, with the formulas stated and a low-confidence flag when
there are too few trades; an empty history is a defined empty state, not misleading
zeros. Each trade carries a journal (thesis, mistakes, lessons, tags). A
reconciliation tool recomputes the account two independent ways and reports any
discrepancy rather than silently fixing it, alongside structural integrity checks
(negative cash, oversold, impossible average, invalid state). A portfolio-context
service shapes positions, capital, exposure, risk and recent trades for the future
Orchestrator to query as a tool.

### Endpoints

All under `/api/v1/portfolio`: `capabilities`, `overview`, `capital`, `ledger`,
`deposit`, `withdraw`, `positions/open`, `positions/open-from-plan`,
`positions/{id}/add`, `positions/{id}/exit`, `positions/{id}/stop` (and
`/stop/breakeven`), `positions/{id}/targets`, `positions`, `positions/{id}`,
`closed`, `positions/{id}/journal`, `analytics`, `equity-history`, `snapshot`,
`reconcile` and `context`. Persistence is best-effort: a database is used when
configured (migration `0005_portfolio`, ten tables), and without one the service
keeps state in memory for the session and says so plainly.

### Frontend

A **Portfolio** module with tabs for Overview, Open positions, Closed trades, Capital
& ledger and Performance, a position-detail view (lifecycle and stop history, exit and
stop controls, journal), and a form to record a trade. Unknown prices show an em-dash,
stale prices are marked, and a reconciliation warning surfaces at the top if the
account does not balance.

### Scope boundary

Phase 8 records and manages trades. It does **not** backtest (Phase 9), run the AI
self-improvement journal (Phase 10), schedule monitoring, send alerts, or touch a
broker. The application never places a real trade.

---

## Requirements

| Tool | Version | Notes |
|---|---|---|
| Node.js | 20+ | `node -v` |
| Python | 3.11+ (verified on 3.14.0) | `python --version` |
| PostgreSQL | 14+ | Optional for Phase 1 — see below |

PostgreSQL is **optional right now**. Without it the backend starts normally and the
dashboard reports `Database: Not configured`. Migrations are the only thing that
require a live database.

---

## Setup

### 1. Backend

Dependencies are declared as minimum versions rather than exact pins: the interpreter
here (3.14) is newer than any pin predating it, and pip resolves each floor to a release
with a matching wheel, so nothing compiles locally. `SETUP.cmd` records what actually
resolved in `backend/requirements.lock.txt`. pandas and numpy stay commented out until
Phase 2 needs them.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env
```

### 2. Frontend

```powershell
cd frontend
npm install
copy .env.example .env.local      # optional; defaults work for local dev
```

### 3. Database (optional, needed for migrations)

**Recommended: the bundled Docker service.** It pins PostgreSQL 16 and presets the
credentials, so `backend/.env` needs no editing and no schema grants are required (the
official image makes `POSTGRES_USER` the owner of `POSTGRES_DB`).

```bash
docker compose up -d db
docker compose ps          # expect state "running (healthy)"
```

The container publishes **port 5433** on the host, because a native PostgreSQL install
may already own 5432. `backend/.env` is already set to match:

```env
DATABASE_URL=postgresql+psycopg://swingpilot:swingpilot@localhost:5433/swingpilot
```

> **Port note.** A native PostgreSQL service and the Compose service cannot share a port.
> Compose therefore defaults to host port 5433, so both can run side by side. Override it
> with `DB_HOST_PORT` if 5433 is also taken, and match the value in `backend/.env`.

**Alternative: a native install.** Only needed if you would rather not use Docker. Create the database:

```sql
CREATE DATABASE swingpilot;
CREATE USER swingpilot WITH PASSWORD 'choose-your-own';
GRANT ALL PRIVILEGES ON DATABASE swingpilot TO swingpilot;
ALTER DATABASE swingpilot OWNER TO swingpilot;

-- PostgreSQL 15 and later revoke CREATE on the public schema from PUBLIC.
-- Without this grant, `alembic upgrade head` fails with
-- "permission denied for schema public".
\c swingpilot
GRANT ALL ON SCHEMA public TO swingpilot;
```

Then set the URL in `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg://swingpilot:your-password@localhost:5432/swingpilot
```

Apply the migrations:

```bash
cd backend
alembic upgrade head
```

This creates `app_settings` and `system_events`. Market, instrument and trade tables
arrive with the phases that actually populate them.

---

## Updating to a new phase

When a phase adds dependencies or tables, re-run the installer — it is safe to run again
and will reuse the existing virtual environment:

```
Double-click SETUP.cmd
```

Phase 2 added `yfinance` and migration `0002_market`. Phase 3 added migration
`0003_scanner` (stocks, watchlists, watchlist items, candidate marks, scan runs and
scan results) and needs no new dependencies.

---

## Running the app

Two terminals:

```bash
# Terminal 1 - backend on http://127.0.0.1:8000
cd backend
uvicorn app.main:app --reload

# Terminal 2 - frontend on http://localhost:5173
cd frontend
npm run dev
```

Open <http://localhost:5173>. API documentation is at <http://127.0.0.1:8000/docs>.

In development the frontend calls `/api/...` and Vite proxies those requests to
FastAPI, so the browser never needs the backend host and CORS stays out of the way.

---

## Verifying the installation

Run these in order; each one checks something real.

```bash
# 0. Repository pre-flight (no dependencies required)
python scripts/verify_setup.py

# 1. Backend tests
cd backend
pytest                                   # expect: 684 passed

# 2. Backend liveness (with uvicorn running)
curl http://127.0.0.1:8000/api/v1/health

# 3. Database connectivity, reported honestly
curl http://127.0.0.1:8000/api/v1/health/database

# 4. Aggregate status
curl http://127.0.0.1:8000/api/v1/health/system

# 5. Frontend type check, tests and production build
cd ../frontend
npm run typecheck
npm run test                             # expect: 98 passed
npm run build
```

What the database check returns, and what it means:

| `status` | Meaning |
|---|---|
| `not_configured` | `DATABASE_URL` is blank. The layer is built; there is nothing to connect to. |
| `unavailable` | A URL is set but the server refused or timed out. `detail` carries the real error. |
| `ok` | A live `SELECT 1` succeeded. `server_version` and the applied Alembic revision are real values read from the server. |

---

## Project structure

```
SwingPilotAI/
├── backend/
│   ├── app/
│   │   ├── api/v1/            # Versioned routes (health, meta)
│   │   ├── core/              # Settings, logging, runtime, phase registry
│   │   ├── db/                # Declarative base, engine/session, health check
│   │   ├── models/            # SQLAlchemy models
│   │   ├── schemas/           # Pydantic request/response models
│   │   ├── analysis/          # Pure-Python engines: indicators, quality, trend,
│   │   │                      #   breadth, sectors, volatility, levels, regime
│   │   ├── scanner/           # Eligibility filters, metrics, profiles, engine
│   │   ├── technical/         # Trend, momentum, volume, structure, S/R,
│   │   │                      #   volatility, setups, trade levels, scoring
│   │   ├── fundamentals/      # Metrics, trends, quality, red flags, valuation
│   │   ├── news/              # Classification, analysis, dedupe, events
│   │   ├── research/          # Combined view, report, narrative, AI boundary
│   │   ├── decision/          # Signals, setups, levels, risk/reward, critic,
│   │   │                      #   decision, scenarios, ranking, plan, safety
│   │   ├── data/              # Provider layer (Yahoo), cache, universe
│   │   ├── services/          # Orchestration (market_service.py)
│   │   └── main.py            # App factory, CORS, lifespan
│   ├── alembic/               # Migration environment and versions
│   ├── tests/                 # pytest suite
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ui/            # shadcn-style primitives
│   │   │   ├── layout/        # AppShell, Sidebar, Topbar, status indicator
│   │   │   └── states/        # Loading, error, empty, phase placeholder
│   │   ├── config/            # Navigation definition
│   │   ├── hooks/             # Polled query hook, system health hooks
│   │   ├── lib/               # Typed API client, helpers
│   │   ├── routes/            # Overview, System, module placeholders
│   │   └── types/             # Types mirroring backend schemas
│   └── package.json
├── scripts/verify_setup.py    # Standard-library pre-flight check
├── docker-compose.yml         # Optional local PostgreSQL
└── .gitignore
```

---

## Architecture decisions

**The engine is created lazily.** A missing or unreachable database must not stop the
API from starting; if it did, you could not use the dashboard to find out *why* the
database is unreachable. `app/db/health.py` never raises — it returns a status that the
UI renders verbatim.

**The roadmap lives in the backend.** `app/core/phases.py` is the single source of truth
for which phases are built. The dashboard reads it from `/api/v1/meta`, so a module page
cannot claim a capability the backend does not list. A test asserts that only delivered
phases are marked `implemented`.

**Credentials never reach the browser.** Only `VITE_`-prefixed variables are bundled, and
none of them is a secret. The backend masks the password before returning any connection
string, so the diagnostics page can show the URL safely.

**Sage & Ivory, light-first.** The original brief called for a dark Bloomberg-style
terminal; that was changed on 2026-11-29 to a calm light theme — ivory page, white cards,
pale sage surfaces, muted forest sage accent — with roomier type and plain-English labels.
The three status colours (`#2E7D4F` bull, `#C0392B` bear, `#C9961E` caution) were checked
with a palette validator rather than chosen by eye: they pass the lightness-band, chroma,
colour-blind-separation and contrast checks against the ivory surface. Every text ink meets
WCAG AA for body text, the weakest being 4.86:1. Status is never conveyed by colour alone —
each state carries an icon and a word.

**Interactive, but never with invented data.** The dashboard has a live "Check now" button,
a searchable and filterable grid of the ten areas, an expandable roadmap, copy-to-clipboard
commands, and a response-time sparkline. The sparkline plots round trips this browser has
actually measured during the session and renders nothing until two real samples exist. No
module shows a price, signal or metric it does not have.

**shadcn-style components, written in-repo.** shadcn/ui is a copy-in pattern rather than a
dependency; the primitives in `src/components/ui/` follow its conventions (`cn`,
`class-variance-authority` variants) and `components.json` is configured so the CLI can
add more later. They are sized for density rather than the default spacious look.

**One small fetch hook instead of a data layer.** Phase 1 has two endpoints, so
`usePolledQuery` is deliberately minimal. `src/hooks/usePolledQuery.ts` is the single place
to swap in TanStack Query when caching needs grow.

**Explicit constraint naming in SQLAlchemy.** `app/db/base.py` sets a naming convention so
Alembic autogenerate stays deterministic once many migrations exist.

---

## Configuration reference

All backend settings live in `backend/.env` (see `backend/.env.example`).

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `development` | One of `development`, `test`, `staging`, `production` — validated at startup |
| `DEBUG` | `true` | Verbose logging |
| `BACKEND_HOST` / `BACKEND_PORT` | `127.0.0.1` / `8000` | Bind address |
| `API_V1_PREFIX` | `/api/v1` | Route prefix |
| `CORS_ORIGINS` | `http://localhost:5173,…` | Comma-separated allowed origins |
| `DATABASE_URL` | *(blank)* | `postgresql+psycopg://user:pass@host:port/db` |
| `DB_CONNECT_TIMEOUT` | `5` | Seconds before a connection attempt fails |
| `DEFAULT_HOLDING_PERIOD_DAYS` | `10` | Swing horizon; configurable per strategy later |
| `DEFAULT_RISK_PER_TRADE_PCT` | `1.0` | Rejected outside 0–10 as a safety guard |

Frontend variables are in `frontend/.env.example`. Reminder: anything prefixed `VITE_`
ends up in the public bundle.

---

## Troubleshooting

**Dashboard shows "Backend unreachable".** The API is not running, or it is on another
port. Start it with `uvicorn app.main:app --reload` from `backend/`, and check
`VITE_BACKEND_PROXY` in `frontend/.env.local`.

**`Database: Not configured`.** Expected when `DATABASE_URL` is blank. Fill it in and
restart uvicorn — settings are read once at startup.

**`Database: Unavailable`.** The `detail` field on the System page carries the driver's
actual error. Check the port first: the Compose database is on **5433**, while a native
PostgreSQL install is usually on 5432. `docker compose ps` should report
`running (healthy)`. Common causes: PostgreSQL not running, wrong port, wrong password, or the
database not created yet.

**`alembic upgrade head` exits with "DATABASE_URL is not set".** Migrations need a real
database; this is intentional rather than a silent no-op.

**`npm install` fails behind a proxy or firewall.** The registry must be reachable;
nothing in this repo vendors its dependencies.

**Windows `psycopg` build errors.** `requirements.txt` pins `psycopg[binary]`, which ships
wheels. Install into a virtual environment rather than globally.

---

## Roadmap

| Phase | Area | Status |
|---|---|---|
| 1 | Foundation & Architecture | **Implemented** |
| 2 | Market Intelligence | **Implemented** |
| 3 | Stock Universe & Scanner | **Implemented** |
| 4 | Technical Analysis Engine | **Implemented** |
| 5 | Fundamental & News Intelligence | **Implemented** |
| 6 | AI Trade Decision Engine | **Implemented** |
| 7 | Risk Management & Position Sizing | **Implemented** |
| 8 | Portfolio & Trade Management | **Implemented** |
| 9 | Strategy Lab & Backtesting | Planned |
| 10 | AI Trading Journal & Intelligence | Planned |

Phases are built one at a time, each implemented, tested, verified and documented before
the next begins.

---

## Financial safety

SwingPilot AI is an analytical research and paper-trading platform. It does **not** place
real trades, execute orders, or connect to a broker for order placement. It does not
present analysis as a guarantee, and it does not treat model confidence as a validated
statistical probability. Any future broker integration would require explicit
authorisation and additional safeguards.

Nothing here is investment advice.
