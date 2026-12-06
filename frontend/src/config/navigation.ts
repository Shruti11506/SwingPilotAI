import {
  Activity,
  BarChart3,
  BookOpen,
  Brain,
  FlaskConical,
  Gauge,
  LayoutDashboard,
  Library,
  Newspaper,
  Radar,
  ShieldCheck,
  Wallet,
  MessageSquare,
  type LucideIcon,
} from 'lucide-react'

export interface NavModule {
  /** Route path. */
  path: string
  label: string
  icon: LucideIcon
  /** Phase that delivers this module. */
  phase: number
  /** True only when the module is genuinely built. */
  available: boolean
  /** One line shown on the module's placeholder page. */
  summary: string
}

export const NAV_MODULES: NavModule[] = [
  {
    path: '/',
    label: 'Overview',
    icon: LayoutDashboard,
    phase: 1,
    available: true,
    summary: 'System status, configuration and build progress.',
  },
  {
    path: '/market-intelligence',
    label: 'Market Intelligence',
    icon: Activity,
    phase: 2,
    available: true,
    summary:
      'Index trend, market regime, breadth, sector rotation and volatility for NSE.',
  },
  {
    path: '/scanner',
    label: 'Stock Scanner',
    icon: Radar,
    phase: 3,
    available: true,
    summary:
      'Screen the universe by liquidity, volume, relative strength, breakouts and pullbacks.',
  },
  {
    path: '/technical-analysis',
    label: 'Technical Analysis',
    icon: BarChart3,
    phase: 4,
    available: true,
    summary:
      'Candlestick charts with EMA, RSI, MACD, ATR, volume and structure detection.',
  },
  {
    path: '/fundamental-news',
    label: 'Fundamental & News',
    icon: Newspaper,
    phase: 5,
    available: true,
    summary: 'Financials, quality score, red flags, valuation, news impact and corporate events.',
  },
  {
    path: '/ai-research',
    label: 'AI Trade Research',
    icon: Brain,
    phase: 6,
    available: true,
    summary:
      'Grounded trade theses with bullish, bearish and devil’s advocate reasoning.',
  },
  {
    path: '/risk',
    label: 'Risk Management',
    icon: ShieldCheck,
    phase: 7,
    available: true,
    summary: 'Position sizing, stop placement, risk/reward and exposure limits.',
  },
  {
    path: '/portfolio',
    label: 'Portfolio',
    icon: Wallet,
    phase: 8,
    available: true,
    summary: 'Paper trades, open positions, P&L and stop/target tracking.',
  },
  {
    path: '/strategy-lab',
    label: 'Strategy Lab',
    icon: FlaskConical,
    phase: 9,
    available: true,
    summary: 'Backtests with equity curve, drawdown, costs and slippage.',
  },
  {
    path: '/journal',
    label: 'Trading Journal',
    icon: BookOpen,
    phase: 10,
    available: false,
    summary: 'Trade reviews, mistake detection and personalised insights.',
  },
  {
    path: '/agent',
    label: 'AI Agent',
    icon: MessageSquare,
    phase: 11,
    available: true,
    summary: 'Conversational AI that reads your portfolio, market data and journal.',
  },
]

/** Delivered alongside the scanner in Phase 3; not one of the ten modules. */
export const UNIVERSE_NAV = {
  path: '/universe',
  label: 'Stock Universe',
  icon: Library,
  phase: 3,
  available: true,
  summary: 'Index constituents, stock search and your watchlists.',
} satisfies NavModule

export const SYSTEM_NAV = {
  path: '/system',
  label: 'System',
  icon: Gauge,
  phase: 1,
  available: true,
  summary: 'Backend, database and configuration diagnostics.',
} satisfies NavModule
