import { useCallback, useEffect, useState } from 'react'
import type { AIContext, JournalEntry, JournalStats, KnowledgeBase, MistakePattern, TradeTag } from '@/components/journal/types'
import {
  createEntry,
  deleteEntry,
  getAIContext,
  getEntries,
  getKnowledgeBase,
  getPatterns,
  getStats,
  getTags,
  updateEntry,
} from '@/components/journal/api'
import { EntryForm } from '@/components/journal/EntryForm'
import { EntryCard } from '@/components/journal/EntryCard'
import { StatsPanel } from '@/components/journal/StatsPanel'
import { PatternsPanel } from '@/components/journal/PatternsPanel'
import { KnowledgePanel } from '@/components/journal/KnowledgePanel'
import { AIContextPanel } from '@/components/journal/AIContextPanel'
import { TabBar } from '@/components/ui/tabs'

type Tab = 'entries' | 'stats' | 'patterns' | 'knowledge' | 'ai-context'

const TABS: { id: Tab; label: string }[] = [
  { id: 'entries', label: 'Trade Entries' },
  { id: 'stats', label: 'Performance' },
  { id: 'patterns', label: 'Mistake Patterns' },
  { id: 'knowledge', label: 'Knowledge Base' },
  { id: 'ai-context', label: 'AI Context' },
]

export default function Journal() {
  const [tab, setTab] = useState<Tab>('entries')
  const [entries, setEntries] = useState<JournalEntry[]>([])
  const [tags, setTags] = useState<TradeTag[]>([])
  const [stats, setStats] = useState<JournalStats | null>(null)
  const [patterns, setPatterns] = useState<MistakePattern[]>([])
  const [kb, setKb] = useState<KnowledgeBase | null>(null)
  const [aiCtx, setAiCtx] = useState<AIContext | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<JournalEntry | null>(null)
  const [filterOutcome, setFilterOutcome] = useState('')
  const [filterSetup, setFilterSetup] = useState('')

  const loadEntries = useCallback(async () => {
    const data = await getEntries({ outcome: filterOutcome || undefined, setup_type: filterSetup || undefined })
    setEntries(data)
  }, [filterOutcome, filterSetup])

  useEffect(() => {
    setLoading(true)
    setError(null)
    Promise.all([
      getTags().then(setTags),
      loadEntries(),
    ]).catch(e => setError(e.message)).finally(() => setLoading(false))
  }, [loadEntries])

  useEffect(() => {
    if (tab === 'stats' && !stats) {
      getStats().then(setStats).catch(e => setError(e.message))
    }
    if (tab === 'patterns' && patterns.length === 0) {
      getPatterns().then(setPatterns).catch(e => setError(e.message))
    }
    if (tab === 'knowledge' && !kb) {
      getKnowledgeBase().then(setKb).catch(e => setError(e.message))
    }
    if (tab === 'ai-context' && !aiCtx) {
      getAIContext().then(setAiCtx).catch(e => setError(e.message))
    }
  }, [tab])  // eslint-disable-line react-hooks/exhaustive-deps

  const handleCreate = async (data: Record<string, unknown>) => {
    await createEntry(data)
    setShowForm(false)
    await loadEntries()
    // Invalidate lazy-loaded panels
    setStats(null); setKb(null); setAiCtx(null)
  }

  const handleUpdate = async (data: Record<string, unknown>) => {
    if (!editing) return
    await updateEntry(editing.id, data)
    setEditing(null)
    await loadEntries()
    setStats(null); setKb(null); setAiCtx(null)
  }

  const handleDelete = async (id: number) => {
    if (!window.confirm('Delete this entry?')) return
    await deleteEntry(id)
    await loadEntries()
    setStats(null); setKb(null); setAiCtx(null)
  }

  return (
    <div className="min-h-screen bg-stone-50 p-6">
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-2xl font-semibold text-stone-900">Trading Journal</h1>
        <p className="text-stone-500 text-sm mt-1">
          Log trades, track your process, and let AI surface recurring patterns.
        </p>
      </div>

      {error && (
        <div className="mb-4 bg-red-50 border border-red-200 rounded px-4 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Tabs */}
      <TabBar
        tabs={TABS}
        active={tab}
        onChange={setTab}
        ariaLabel="Trading journal sections"
        className="mb-6"
      />

      {/* Entries tab */}
      {tab === 'entries' && (
        <div>
          {/* Controls */}
          <div className="flex flex-wrap items-center gap-3 mb-4">
            <button
              onClick={() => { setShowForm(true); setEditing(null) }}
              className="px-4 py-2 bg-stone-800 text-white text-sm rounded hover:bg-stone-700 transition-colors"
            >
              + Log Trade
            </button>
            <select
              value={filterOutcome}
              onChange={e => setFilterOutcome(e.target.value)}
              className="border border-stone-200 rounded px-2 py-1.5 text-sm text-stone-700 bg-white"
            >
              <option value="">All outcomes</option>
              {['win', 'loss', 'breakeven', 'open'].map(o => (
                <option key={o} value={o}>{o.charAt(0).toUpperCase() + o.slice(1)}</option>
              ))}
            </select>
            <select
              value={filterSetup}
              onChange={e => setFilterSetup(e.target.value)}
              className="border border-stone-200 rounded px-2 py-1.5 text-sm text-stone-700 bg-white"
            >
              <option value="">All setups</option>
              {['Breakout', 'Pullback', 'Momentum', 'Reversal', 'Gap Fill', 'Range Break', 'Other'].map(s => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>

          {/* New entry form */}
          {showForm && (
            <div className="bg-white border border-stone-200 rounded-lg p-6 mb-4">
              <h2 className="text-base font-semibold text-stone-900 mb-4">New Trade Entry</h2>
              <EntryForm tags={tags} onSubmit={handleCreate} onCancel={() => setShowForm(false)} />
            </div>
          )}

          {/* Edit form */}
          {editing && (
            <div className="bg-white border border-stone-200 rounded-lg p-6 mb-4">
              <h2 className="text-base font-semibold text-stone-900 mb-4">Edit Entry — {editing.symbol}</h2>
              <EntryForm
                initial={editing}
                tags={tags}
                onSubmit={handleUpdate}
                onCancel={() => setEditing(null)}
              />
            </div>
          )}

          {/* Entry list */}
          {loading ? (
            <p className="text-stone-400 text-sm">Loading entries…</p>
          ) : entries.length === 0 ? (
            <div className="text-center py-16 text-stone-400">
              <p className="text-lg">No entries yet.</p>
              <p className="text-sm mt-1">Click "Log Trade" to record your first trade review.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {entries.map(e => (
                <EntryCard
                  key={e.id}
                  entry={e}
                  onClick={() => { setEditing(e); setShowForm(false) }}
                  onDelete={() => handleDelete(e.id)}
                />
              ))}
            </div>
          )}
        </div>
      )}

      {/* Stats tab */}
      {tab === 'stats' && (
        <div>
          {!stats ? (
            <p className="text-stone-400 text-sm">Loading performance data…</p>
          ) : (
            <StatsPanel stats={stats} />
          )}
        </div>
      )}

      {/* Patterns tab */}
      {tab === 'patterns' && (
        <PatternsPanel patterns={patterns} onRefresh={setPatterns} />
      )}

      {/* Knowledge tab */}
      {tab === 'knowledge' && (
        <div>
          {!kb ? (
            <p className="text-stone-400 text-sm">Loading knowledge base…</p>
          ) : (
            <KnowledgePanel kb={kb} />
          )}
        </div>
      )}

      {/* AI Context tab */}
      {tab === 'ai-context' && (
        <div>
          {!aiCtx ? (
            <p className="text-stone-400 text-sm">Loading AI context…</p>
          ) : (
            <AIContextPanel ctx={aiCtx} />
          )}
        </div>
      )}
    </div>
  )
}
