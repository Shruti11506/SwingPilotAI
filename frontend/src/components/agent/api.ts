// Phase 11 — Agent API helpers

import type {
  ChatResponse,
  Conversation,
  Message,
  MonitoringTask,
} from './types'

const BASE = '/api/v1/agent'

// ---- Conversations --------------------------------------------------------

export async function fetchConversations(): Promise<Conversation[]> {
  const r = await fetch(`${BASE}/conversations`)
  if (!r.ok) throw new Error('Failed to load conversations')
  return r.json()
}

export async function fetchMessages(conversationId: number): Promise<Message[]> {
  const r = await fetch(`${BASE}/conversations/${conversationId}/messages`)
  if (!r.ok) throw new Error('Failed to load messages')
  return r.json()
}

export async function deleteConversation(id: number): Promise<void> {
  const r = await fetch(`${BASE}/conversations/${id}`, { method: 'DELETE' })
  if (!r.ok) throw new Error('Failed to delete conversation')
}

export async function updateConversationTitle(id: number, title: string): Promise<void> {
  const r = await fetch(`${BASE}/conversations/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title }),
  })
  if (!r.ok) throw new Error('Failed to update conversation')
}

// ---- Chat -----------------------------------------------------------------

export async function sendChat(
  message: string,
  conversationId?: number
): Promise<ChatResponse> {
  const r = await fetch(`${BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, conversation_id: conversationId ?? null }),
  })
  if (!r.ok) throw new Error('Chat request failed')
  return r.json()
}

// ---- Monitoring -----------------------------------------------------------

export async function fetchMonitoringTasks(
  status?: string
): Promise<MonitoringTask[]> {
  const url = status
    ? `${BASE}/monitoring?status=${encodeURIComponent(status)}`
    : `${BASE}/monitoring`
  const r = await fetch(url)
  if (!r.ok) throw new Error('Failed to load monitoring tasks')
  return r.json()
}

export async function createMonitoringTask(data: {
  symbol: string
  condition_type: string
  condition_params: Record<string, unknown>
  note?: string
}): Promise<MonitoringTask> {
  const r = await fetch(`${BASE}/monitoring`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!r.ok) throw new Error('Failed to create monitoring task')
  return r.json()
}

export async function deleteMonitoringTask(id: number): Promise<void> {
  const r = await fetch(`${BASE}/monitoring/${id}`, { method: 'DELETE' })
  if (!r.ok) throw new Error('Failed to delete monitoring task')
}

export async function updateMonitoringStatus(
  id: number,
  status: string
): Promise<MonitoringTask> {
  const r = await fetch(`${BASE}/monitoring/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  })
  if (!r.ok) throw new Error('Failed to update monitoring task')
  return r.json()
}
