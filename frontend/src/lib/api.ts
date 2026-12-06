/**
 * Typed API client.
 *
 * In development requests go to /api and Vite proxies them to FastAPI.
 * In other environments set VITE_API_BASE_URL. No API keys belong here: the
 * browser bundle is public, so secrets stay on the backend.
 */

import type { AppMeta, DatabaseHealth, ServiceHealth, SystemHealth } from '@/types/api'
import type { MarketOverview } from '@/types/market'
import type {
  ScanHistoryEntry,
  ScanRequest,
  ScanResponse,
  UniverseDetail,
  UniverseList,
  ProfileInfo,
  StockInfo,
  WatchlistInfo,
  MarkValue,
} from '@/types/scanner'
import type { ChartData, ComparisonOut, TechnicalReport } from '@/types/technical'
import type {
  Budget,
  Comparison,
  DecisionCapabilities,
  DecisionResult,
  Fusion,
  Opportunity,
  Preferences,
  Safety,
  SetupClassification,
  TradeLevels,
  TradePlan,
  Critic as CriticReport,
} from '@/types/decision'
import type {
  Drawdown,
  LossLimit,
  PortfolioRisk,
  PortfolioStress,
  PositionSizing,
  ProposalInput,
  RiskAssessment,
  RiskCapabilities,
  RiskProfile,
  RiskProfileUpdate,
} from '@/types/risk'
import type {
  CombinedIntelligence,
  CompanyProfile,
  EventsFeed,
  FundamentalComparison,
  MetricsBundle,
  NewsFeed,
  ProvidersInfo,
  Quality,
  RedFlags,
  ResearchReport,
  Trends,
  Valuation,
} from '@/types/research'
import type {
  CapitalSummary,
  EquityPoint,
  ExitInput,
  Journal,
  JournalInput,
  LedgerPage,
  OpenManualInput,
  OpenResult,
  Overview as PortfolioOverviewData,
  Position,
  PositionDetail,
  Performance as PortfolioPerformance,
  PortfolioCapabilities,
  Reconciliation,
} from '@/types/portfolio'

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')
const API_PREFIX = '/api/v1'
const DEFAULT_TIMEOUT_MS = Number(import.meta.env.VITE_API_TIMEOUT_MS ?? 8000)

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number | null,
    readonly path: string,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs: number = DEFAULT_TIMEOUT_MS,
): Promise<T> {
  const url = `${BASE_URL}${API_PREFIX}${path}`
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)

  try {
    const response = await fetch(url, {
      ...init,
      signal: controller.signal,
      headers: { Accept: 'application/json', ...(init.headers ?? {}) },
    })

    if (!response.ok) {
      let detail = `${response.status} ${response.statusText}`
      try {
        const body = (await response.json()) as { detail?: string }
        if (body?.detail) detail = body.detail
      } catch {
        // Response had no JSON body; the status line is the best we have.
      }
      throw new ApiError(detail, response.status, path)
    }

    if (response.status === 204) return undefined as T
    return (await response.json()) as T
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError(
        `Request timed out after ${timeoutMs}ms. Is the backend running?`,
        null,
        path,
      )
    }
    throw new ApiError(
      error instanceof Error ? error.message : 'Network request failed',
      null,
      path,
    )
  } finally {
    clearTimeout(timer)
  }
}

// Market requests download and analyse a lot of history, so they get a longer
// ceiling than the health checks.
const MARKET_TIMEOUT_MS = Number(import.meta.env.VITE_MARKET_TIMEOUT_MS ?? 90000)
// A scan downloads bars for every stock in the universe, so it gets the longest ceiling.
const SCAN_TIMEOUT_MS = Number(import.meta.env.VITE_SCAN_TIMEOUT_MS ?? 240000)

export const api = {
  health: () => request<ServiceHealth>('/health'),
  databaseHealth: () => request<DatabaseHealth>('/health/database'),
  systemHealth: () => request<SystemHealth>('/health/system'),
  meta: () => request<AppMeta>('/meta'),

  marketOverview: (withBreadth = true) =>
    request<MarketOverview>(`/market/overview?breadth=${withBreadth}`, {}, MARKET_TIMEOUT_MS),
  marketSources: () => request<Record<string, unknown>>('/market/sources'),

  // --- universe -----------------------------------------------------------
  universes: () => request<UniverseList>('/universe'),
  universe: (key: string) => request<UniverseDetail>(`/universe/${key}`, {}, MARKET_TIMEOUT_MS),
  searchStocks: (q: string) =>
    request<StockInfo[]>(`/universe/search?q=${encodeURIComponent(q)}`),
  watchlists: () => request<WatchlistInfo[]>('/universe/watchlists/all'),
  createWatchlist: (name: string, description?: string) =>
    request<WatchlistInfo>('/universe/watchlists', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, description }),
    }),
  deleteWatchlist: (id: number) =>
    request<void>(`/universe/watchlists/${id}`, { method: 'DELETE' }),
  addToWatchlist: (id: number, symbol: string) =>
    request<Record<string, unknown>>(`/universe/watchlists/${id}/symbols`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symbol }),
    }),
  removeFromWatchlist: (id: number, symbol: string) =>
    request<void>(`/universe/watchlists/${id}/symbols/${encodeURIComponent(symbol)}`, {
      method: 'DELETE',
    }),
  marks: () => request<Record<string, MarkValue>>('/universe/marks/all'),
  setMark: (symbol: string, mark: MarkValue) =>
    request<Record<string, unknown>>('/universe/marks', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symbol, mark }),
    }),

  // --- scanner ------------------------------------------------------------
  scanProfiles: () => request<ProfileInfo[]>('/scanner/profiles'),
  customCriteria: () => request<Record<string, unknown>>('/scanner/custom-criteria'),
  runScan: (payload: ScanRequest) =>
    request<ScanResponse>(
      '/scanner/scan',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      },
      SCAN_TIMEOUT_MS,
    ),
  scanHistory: () => request<ScanHistoryEntry[]>('/scanner/history'),
  scoreMethod: () => request<Record<string, unknown>>('/scanner/score-method'),

  // --- technical analysis -------------------------------------------------
  analyzeStock: (symbol: string, timeframe = 'daily') =>
    request<TechnicalReport>(
      `/technical/analyze/${encodeURIComponent(symbol)}?timeframe=${timeframe}`,
      {},
      MARKET_TIMEOUT_MS,
    ),
  technicalChart: (symbol: string, timeframe = 'daily') =>
    request<ChartData>(
      `/technical/chart/${encodeURIComponent(symbol)}?timeframe=${timeframe}`,
      {},
      MARKET_TIMEOUT_MS,
    ),
  compareStocks: (symbols: string[], timeframe = 'daily') =>
    request<ComparisonOut>(
      '/technical/compare',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ symbols, timeframe }),
      },
      MARKET_TIMEOUT_MS,
    ),
  technicalCapabilities: () => request<Record<string, unknown>>('/technical/capabilities'),

  // --- fundamentals (Phase 5) ---------------------------------------------
  // These fetch statements, a profile and valuation inputs per symbol, which is
  // several upstream calls, so they take the longer market ceiling.
  providersInfo: () => request<ProvidersInfo>('/fundamentals/providers'),
  companyProfile: (symbol: string, refresh = false) =>
    request<CompanyProfile>(
      `/fundamentals/profile/${encodeURIComponent(symbol)}?refresh=${refresh}`,
      {},
      MARKET_TIMEOUT_MS,
    ),
  fundamentalMetrics: (symbol: string, kind = 'annual', refresh = false) =>
    request<MetricsBundle>(
      `/fundamentals/metrics/${encodeURIComponent(symbol)}?kind=${kind}&refresh=${refresh}`,
      {},
      MARKET_TIMEOUT_MS,
    ),
  financialTrends: (symbol: string, kind = 'annual') =>
    request<Trends>(
      `/fundamentals/trends/${encodeURIComponent(symbol)}?kind=${kind}`,
      {},
      MARKET_TIMEOUT_MS,
    ),
  companyQuality: (symbol: string, kind = 'annual') =>
    request<Quality>(
      `/fundamentals/quality/${encodeURIComponent(symbol)}?kind=${kind}`,
      {},
      MARKET_TIMEOUT_MS,
    ),
  financialRedFlags: (symbol: string, kind = 'annual') =>
    request<RedFlags>(
      `/fundamentals/red-flags/${encodeURIComponent(symbol)}?kind=${kind}`,
      {},
      MARKET_TIMEOUT_MS,
    ),
  valuation: (symbol: string, peers?: string[]) =>
    request<Valuation>(
      `/fundamentals/valuation/${encodeURIComponent(symbol)}` +
        (peers && peers.length ? `?peers=${encodeURIComponent(peers.join(','))}` : ''),
      {},
      MARKET_TIMEOUT_MS,
    ),
  compareFundamentals: (symbols: string[], kind = 'annual') =>
    request<FundamentalComparison>(
      `/fundamentals/compare?symbols=${encodeURIComponent(symbols.join(','))}&kind=${kind}`,
      {},
      SCAN_TIMEOUT_MS,
    ),

  // --- news and corporate events (Phase 5) --------------------------------
  companyNews: (symbol: string, refresh = false) =>
    request<NewsFeed>(
      `/news/company/${encodeURIComponent(symbol)}?refresh=${refresh}`,
      {},
      MARKET_TIMEOUT_MS,
    ),
  sectorNews: (sectorKey: string) =>
    request<NewsFeed>(`/news/sector/${encodeURIComponent(sectorKey)}`, {}, MARKET_TIMEOUT_MS),
  newsSectors: () => request<Record<string, unknown>>('/news/sectors'),
  corporateEvents: (symbol: string, refresh = false) =>
    request<EventsFeed>(
      `/news/events/${encodeURIComponent(symbol)}?refresh=${refresh}`,
      {},
      MARKET_TIMEOUT_MS,
    ),

  // --- research (Phase 5) -------------------------------------------------
  combinedIntelligence: (symbol: string, kind = 'annual') =>
    request<CombinedIntelligence>(
      `/research/combined/${encodeURIComponent(symbol)}?kind=${kind}`,
      {},
      SCAN_TIMEOUT_MS,
    ),
  // The full report fetches statements, prices, news and events, so it gets the
  // longest ceiling of any route in the app.
  researchReport: (symbol: string, kind = 'annual', refresh = false, peers?: string[]) =>
    request<ResearchReport>(
      `/research/report/${encodeURIComponent(symbol)}?kind=${kind}&refresh=${refresh}` +
        (peers && peers.length ? `&peers=${encodeURIComponent(peers.join(','))}` : ''),
      {},
      SCAN_TIMEOUT_MS,
    ),
  aiStatus: () => request<Record<string, unknown>>('/research/ai-status'),

  // --- trade decisions (Phase 6) ------------------------------------------
  // The plan runs the whole pipeline over five upstream sources, so it takes
  // the longest ceiling in the client.
  decisionCapabilities: () => request<DecisionCapabilities>('/decision/capabilities'),
  tradeSignals: (symbol: string, refresh = false) =>
    request<Fusion>(
      `/decision/signals/${encodeURIComponent(symbol)}?refresh=${refresh}`,
      {},
      MARKET_TIMEOUT_MS,
    ),
  tradeSetup: (symbol: string, refresh = false) =>
    request<SetupClassification>(
      `/decision/setup/${encodeURIComponent(symbol)}?refresh=${refresh}`,
      {},
      MARKET_TIMEOUT_MS,
    ),
  tradeOpportunity: (symbol: string, refresh = false) =>
    request<Opportunity>(
      `/decision/opportunity/${encodeURIComponent(symbol)}?refresh=${refresh}`,
      {},
      MARKET_TIMEOUT_MS,
    ),
  tradeLevels: (symbol: string, riskPreference = 'moderate', setupKey?: string) =>
    request<TradeLevels>(
      `/decision/levels/${encodeURIComponent(symbol)}?risk_preference=${riskPreference}` +
        (setupKey ? `&setup_key=${encodeURIComponent(setupKey)}` : ''),
      {},
      MARKET_TIMEOUT_MS,
    ),
  tradeSafety: (symbol: string) =>
    request<Safety>(`/decision/safety/${encodeURIComponent(symbol)}`, {}, MARKET_TIMEOUT_MS),
  tradeCritic: (symbol: string) =>
    request<CriticReport>(`/decision/critic/${encodeURIComponent(symbol)}`, {}, MARKET_TIMEOUT_MS),
  tradeDecision: (symbol: string) =>
    request<DecisionResult>(
      `/decision/decide/${encodeURIComponent(symbol)}`,
      {},
      SCAN_TIMEOUT_MS,
    ),
  tradeScenarios: (symbol: string, capital?: number, maxLoss?: number) =>
    request<Budget>(
      `/decision/scenarios/${encodeURIComponent(symbol)}` +
        (capital ? `?capital=${capital}` : '') +
        (maxLoss ? `${capital ? '&' : '?'}max_acceptable_loss=${maxLoss}` : ''),
      {},
      MARKET_TIMEOUT_MS,
    ),
  tradePlan: (symbol: string, preferences?: Preferences, refresh = false) =>
    request<TradePlan>(
      `/decision/plan/${encodeURIComponent(symbol)}?refresh=${refresh}`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(preferences ?? {}),
      },
      SCAN_TIMEOUT_MS,
    ),
  compareTradeCandidates: (symbols: string[], preferences?: Preferences) =>
    request<Comparison>(
      '/decision/compare',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ symbols, preferences: preferences ?? {}, refresh: false }),
      },
      SCAN_TIMEOUT_MS,
    ),

  // --- risk management (Phase 7) ------------------------------------------
  riskCapabilities: () => request<RiskCapabilities>('/risk/capabilities'),
  riskProfile: () => request<RiskProfile>('/risk/profile'),
  updateRiskProfile: (changes: RiskProfileUpdate) =>
    request<RiskProfile>('/risk/profile', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(changes),
    }),
  portfolioRisk: () => request<PortfolioRisk>('/risk/portfolio'),
  sizePosition: (proposal: ProposalInput) =>
    request<PositionSizing>('/risk/size', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(proposal),
    }),
  assessTrade: (proposal: ProposalInput) =>
    request<RiskAssessment>('/risk/assess', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(proposal),
    }),
  assessSymbol: (symbol: string, refresh = false) =>
    request<RiskAssessment>(
      `/risk/assess/${encodeURIComponent(symbol)}?refresh=${refresh}`,
      {},
      SCAN_TIMEOUT_MS,
    ),
  lossLimits: () => request<LossLimit[]>('/risk/loss-limits'),
  drawdown: () => request<Drawdown>('/risk/drawdown'),
  portfolioStress: (shockPct = 10, sector?: string) =>
    request<PortfolioStress>(
      `/risk/stress?shock_pct=${shockPct}` + (sector ? `&sector=${encodeURIComponent(sector)}` : ''),
    ),
  // --- portfolio & trade management (Phase 8) -----------------------------
  portfolioCapabilities: () => request<PortfolioCapabilities>('/portfolio/capabilities'),
  portfolioOverview: () =>
    request<PortfolioOverviewData>('/portfolio/overview', {}, MARKET_TIMEOUT_MS),
  portfolioCapital: () => request<CapitalSummary>('/portfolio/capital', {}, MARKET_TIMEOUT_MS),
  portfolioLedger: (limit = 100, offset = 0) =>
    request<LedgerPage>(`/portfolio/ledger?limit=${limit}&offset=${offset}`),
  deposit: (amount: number, note = '') =>
    request<CapitalSummary>('/portfolio/deposit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ amount, note }),
    }),
  withdraw: (amount: number, note = '') =>
    request<CapitalSummary>('/portfolio/withdraw', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ amount, note }),
    }),
  openManual: (input: OpenManualInput) =>
    request<OpenResult>('/portfolio/positions/open', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(input),
    }, MARKET_TIMEOUT_MS),
  openFromPlan: (symbol: string, actualEntryPrice: number, quantity: number, confirm: boolean, actualStop?: number) =>
    request<OpenResult>('/portfolio/positions/open-from-plan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symbol, actual_entry_price: actualEntryPrice, quantity, confirm, actual_stop: actualStop }),
    }, SCAN_TIMEOUT_MS),
  addToPosition: (positionId: number, quantity: number, entryPrice: number, overrideRisk = false) =>
    request<OpenResult>(`/portfolio/positions/${positionId}/add`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ quantity, entry_price: entryPrice, override_risk: overrideRisk }),
    }, MARKET_TIMEOUT_MS),
  exitPosition: (positionId: number, input: ExitInput) =>
    request<{ position_id: number; realized_pnl: number; new_status: string; position: Position }>(
      `/portfolio/positions/${positionId}/exit`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(input),
      }),
  updateStop: (positionId: number, newStop: number, reason = 'user update') =>
    request<PositionDetail>(`/portfolio/positions/${positionId}/stop`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ new_stop: newStop, reason }),
    }),
  stopToBreakeven: (positionId: number) =>
    request<PositionDetail>(`/portfolio/positions/${positionId}/stop/breakeven`, { method: 'POST' }),
  updateTargets: (positionId: number, target1?: number, target2?: number) =>
    request<PositionDetail>(`/portfolio/positions/${positionId}/targets`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target1, target2 }),
    }),
  openPositions: () => request<Position[]>('/portfolio/positions', {}, MARKET_TIMEOUT_MS),
  positionDetail: (positionId: number) =>
    request<PositionDetail>(`/portfolio/positions/${positionId}`, {}, MARKET_TIMEOUT_MS),
  closedTrades: (limit = 50, offset = 0) =>
    request<{ trades: Position[]; total: number; limit: number; offset: number }>(
      `/portfolio/closed?limit=${limit}&offset=${offset}`),
  journal: (positionId: number) => request<Journal>(`/portfolio/positions/${positionId}/journal`),
  updateJournal: (positionId: number, input: JournalInput) =>
    request<Journal>(`/portfolio/positions/${positionId}/journal`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(input),
    }),
  portfolioAnalytics: () => request<PortfolioPerformance>('/portfolio/analytics'),
  equityHistory: () => request<EquityPoint[]>('/portfolio/equity-history'),
  snapshot: () => request<{ at: string; equity: number }>('/portfolio/snapshot', { method: 'POST' }),
  reconcile: () => request<Reconciliation>('/portfolio/reconcile'),

  // --- strategy lab (Phase 9) ---------------------------------------------
  // Generic REST helpers that return { data: T } (axios-style) for Strategy Lab components.
  get: <T = unknown>(path: string) =>
    request<T>(path, {}, SCAN_TIMEOUT_MS).then((data) => ({ data })),
  post: <T = unknown>(path: string, body?: unknown) =>
    request<T>(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }, SCAN_TIMEOUT_MS).then((data) => ({ data })),
  put: <T = unknown>(path: string, body?: unknown) =>
    request<T>(path, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }, SCAN_TIMEOUT_MS).then((data) => ({ data })),
  delete: <T = unknown>(path: string) =>
    request<T>(path, { method: 'DELETE' }, SCAN_TIMEOUT_MS).then((data) => ({ data })),


}
