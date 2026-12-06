import type {
  AIContext,
  JournalEntry,
  JournalStats,
  KnowledgeBase,
  MistakePattern,
  TradeTag,
} from './types'

const BASE = '/api/v1/journal'

async function req<T>(path: string, options?: RequestInit): Promise<T> {
  const r = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!r.ok) {
    const text = await r.text().catch(() => r.statusText)
    throw new Error(text)
  }
  if (r.status === 204) return undefined as T
  return r.json() as Promise<T>
}

// Tags
export const getTags = () => req<TradeTag[]>('/tags')
export const createTag = (name: string, colour: string) =>
  req<TradeTag>('/tags', { method: 'POST', body: JSON.stringify({ name, colour }) })
export const deleteTag = (id: number) =>
  req<void>(`/tags/${id}`, { method: 'DELETE' })

// Entries
export interface EntryFilters {
  symbol?: string
  outcome?: string
  setup_type?: string
  start_date?: string
  end_date?: string
  limit?: number
  offset?: number
}
export const getEntries = (filters: EntryFilters = {}) => {
  const params = new URLSearchParams()
  for (const [k, v] of Object.entries(filters)) {
    if (v !== undefined && v !== '') params.set(k, String(v))
  }
  return req<JournalEntry[]>(`/entries?${params}`)
}
export const getEntry = (id: number) => req<JournalEntry>(`/entries/${id}`)
export const createEntry = (data: Record<string, unknown>) =>
  req<JournalEntry>('/entries', { method: 'POST', body: JSON.stringify(data) })
export const updateEntry = (id: number, data: Record<string, unknown>) =>
  req<JournalEntry>(`/entries/${id}`, { method: 'PATCH', body: JSON.stringify(data) })
export const deleteEntry = (id: number) =>
  req<void>(`/entries/${id}`, { method: 'DELETE' })

// Analytics
export const getStats = () => req<JournalStats>('/stats')
export const getKnowledgeBase = () => req<KnowledgeBase>('/knowledge-base')
export const getPatterns = () => req<MistakePattern[]>('/patterns')
export const refreshPatterns = () =>
  req<MistakePattern[]>('/patterns/refresh', { method: 'POST' })
export const getAIContext = () => req<AIContext>('/ai-context')
