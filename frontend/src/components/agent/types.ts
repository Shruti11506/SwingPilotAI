// Phase 11 — Agent types

export interface Conversation {
  id: number
  title: string | null
  created_at: string
  updated_at: string
  meta: Record<string, unknown> | null
  message_count: number
}

export interface Message {
  id: number
  conversation_id: number
  role: 'user' | 'assistant' | 'system'
  content: string
  intent: string | null
  tool_calls: ToolCallRecord[] | null
  context_snapshot: Record<string, unknown> | null
  created_at: string
}

export interface ToolCallRecord {
  tool: string
  params: Record<string, unknown>
  result: unknown
  error: string | null
  duration_ms: number
}

export interface CriticResult {
  verdict: 'PASS' | 'CAUTION' | 'FAIL'
  issues: string[]
  confidence: number
}

export interface ChatResponse {
  conversation_id: number
  message_id: number
  content: string
  intent: string
  tool_calls: ToolCallRecord[]
  critic: CriticResult
  needs_confirm: boolean
}

export interface MonitoringTask {
  id: number
  symbol: string
  condition_type: string
  condition_params: Record<string, unknown>
  status: string
  created_at: string
  last_checked_at: string | null
  triggered_at: string | null
  trigger_detail: Record<string, unknown> | null
  note: string | null
}
