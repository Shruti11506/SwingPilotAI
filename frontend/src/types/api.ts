/** Types mirroring the backend response models in app/schemas/health.py. */

export type DatabaseStatus = 'ok' | 'not_configured' | 'unavailable'

export interface ServiceHealth {
  status: 'ok'
  app: string
  version: string
  environment: string
  uptime_seconds: number
}

export interface DatabaseHealth {
  status: DatabaseStatus
  url: string | null
  latency_ms: number | null
  server_version: string | null
  migrations_applied: string | null
  detail: string
}

export interface SystemHealth {
  status: 'ok' | 'degraded'
  service: ServiceHealth
  database: DatabaseHealth
}

export type PhaseStatus = 'implemented' | 'planned'

export interface PhaseInfo {
  number: number
  key: string
  title: string
  status: PhaseStatus
  capabilities: string[]
}

export interface AppMeta {
  name: string
  tagline: string
  version: string
  environment: string
  api_prefix: string
  market: string
  default_holding_period_days: number
  default_risk_per_trade_pct: number
  phases: PhaseInfo[]
}
