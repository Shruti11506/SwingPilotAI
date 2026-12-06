import React, { useState } from 'react'
import type { JournalEntry, TradeTag } from './types'

interface Props {
  initial?: Partial<JournalEntry>
  tags: TradeTag[]
  onSubmit: (data: Record<string, unknown>) => Promise<void>
  onCancel: () => void
}

const SETUPS = ['Breakout', 'Pullback', 'Momentum', 'Reversal', 'Gap Fill', 'Range Break', 'Other']
const TIMEFRAMES = ['1m', '5m', '15m', '30m', '1h', '4h', 'D', 'W']
const CONDITIONS = ['Trending Up', 'Trending Down', 'Ranging', 'Volatile', 'Low Volume']

export function EntryForm({ initial = {}, tags, onSubmit, onCancel }: Props) {
  const [form, setForm] = useState({
    symbol: initial.symbol ?? '',
    direction: initial.direction ?? 'long',
    entry_date: initial.entry_date ?? new Date().toISOString().slice(0, 10),
    exit_date: initial.exit_date ?? '',
    entry_price: initial.entry_price ?? '',
    exit_price: initial.exit_price ?? '',
    shares: initial.shares ?? '',
    stop_loss: initial.stop_loss ?? '',
    take_profit: initial.take_profit ?? '',
    setup_type: initial.setup_type ?? '',
    timeframe: initial.timeframe ?? '',
    market_condition: initial.market_condition ?? '',
    emotion_score: initial.emotion_score ?? '',
    followed_plan: initial.followed_plan ?? '',
    pre_trade_notes: initial.pre_trade_notes ?? '',
    post_trade_notes: initial.post_trade_notes ?? '',
    lessons_learned: initial.lessons_learned ?? '',
    tag_ids: initial.tags?.map(t => t.id) ?? [] as number[],
  })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setForm(f => ({ ...f, [k]: e.target.value }))

  const toggleTag = (id: number) =>
    setForm(f => ({
      ...f,
      tag_ids: f.tag_ids.includes(id)
        ? f.tag_ids.filter(t => t !== id)
        : [...f.tag_ids, id],
    }))

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setError(null)
    try {
      const payload: Record<string, unknown> = {
        symbol: form.symbol.toUpperCase(),
        direction: form.direction,
        entry_date: form.entry_date,
        entry_price: Number(form.entry_price),
        shares: Number(form.shares),
        tag_ids: form.tag_ids,
      }
      if (form.exit_date) payload.exit_date = form.exit_date
      if (form.exit_price !== '') payload.exit_price = Number(form.exit_price)
      if (form.stop_loss !== '') payload.stop_loss = Number(form.stop_loss)
      if (form.take_profit !== '') payload.take_profit = Number(form.take_profit)
      if (form.setup_type) payload.setup_type = form.setup_type
      if (form.timeframe) payload.timeframe = form.timeframe
      if (form.market_condition) payload.market_condition = form.market_condition
      if (form.emotion_score !== '') payload.emotion_score = Number(form.emotion_score)
      if (form.followed_plan !== '') payload.followed_plan = form.followed_plan === 'true'
      payload.pre_trade_notes = form.pre_trade_notes
      payload.post_trade_notes = form.post_trade_notes
      payload.lessons_learned = form.lessons_learned
      await onSubmit(payload)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  const lbl = 'block text-xs font-medium text-stone-600 mb-1'
  const inp = 'w-full border border-stone-200 rounded px-2 py-1.5 text-sm text-stone-800 focus:outline-none focus:ring-1 focus:ring-stone-400 bg-white'
  const area = inp + ' resize-none'

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {error && (
        <p className="text-red-600 text-sm bg-red-50 border border-red-200 rounded px-3 py-2">{error}</p>
      )}

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className={lbl}>Symbol *</label>
          <input className={inp} value={form.symbol} onChange={set('symbol')} placeholder="AAPL" required />
        </div>
        <div>
          <label className={lbl}>Direction</label>
          <select className={inp} value={form.direction} onChange={set('direction')}>
            <option value="long">Long</option>
            <option value="short">Short</option>
          </select>
        </div>
        <div>
          <label className={lbl}>Entry Date *</label>
          <input type="date" className={inp} value={form.entry_date} onChange={set('entry_date')} required />
        </div>
        <div>
          <label className={lbl}>Exit Date</label>
          <input type="date" className={inp} value={form.exit_date} onChange={set('exit_date')} />
        </div>
        <div>
          <label className={lbl}>Entry Price *</label>
          <input type="number" step="0.0001" className={inp} value={form.entry_price} onChange={set('entry_price')} required />
        </div>
        <div>
          <label className={lbl}>Exit Price</label>
          <input type="number" step="0.0001" className={inp} value={form.exit_price} onChange={set('exit_price')} />
        </div>
        <div>
          <label className={lbl}>Shares *</label>
          <input type="number" step="0.0001" className={inp} value={form.shares} onChange={set('shares')} required />
        </div>
        <div>
          <label className={lbl}>Stop Loss</label>
          <input type="number" step="0.0001" className={inp} value={form.stop_loss} onChange={set('stop_loss')} />
        </div>
        <div>
          <label className={lbl}>Take Profit</label>
          <input type="number" step="0.0001" className={inp} value={form.take_profit} onChange={set('take_profit')} />
        </div>
        <div>
          <label className={lbl}>Setup Type</label>
          <select className={inp} value={form.setup_type} onChange={set('setup_type')}>
            <option value="">— select —</option>
            {SETUPS.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        <div>
          <label className={lbl}>Timeframe</label>
          <select className={inp} value={form.timeframe} onChange={set('timeframe')}>
            <option value="">— select —</option>
            {TIMEFRAMES.map(t => <option key={t} value={t}>{t}</option>)}
          </select>
        </div>
        <div>
          <label className={lbl}>Market Condition</label>
          <select className={inp} value={form.market_condition} onChange={set('market_condition')}>
            <option value="">— select —</option>
            {CONDITIONS.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <div>
          <label className={lbl}>Emotion Score (1-10)</label>
          <input type="number" min={1} max={10} className={inp} value={form.emotion_score} onChange={set('emotion_score')} />
        </div>
        <div>
          <label className={lbl}>Followed Plan?</label>
          <select className={inp} value={form.followed_plan} onChange={set('followed_plan')}>
            <option value="">— select —</option>
            <option value="true">Yes</option>
            <option value="false">No</option>
          </select>
        </div>
      </div>

      {tags.length > 0 && (
        <div>
          <label className={lbl}>Tags</label>
          <div className="flex flex-wrap gap-2 mt-1">
            {tags.map(tag => (
              <button
                key={tag.id}
                type="button"
                onClick={() => toggleTag(tag.id)}
                className={`px-2.5 py-1 rounded-full text-xs font-medium border transition-colors ${
                  form.tag_ids.includes(tag.id)
                    ? 'text-white border-transparent'
                    : 'bg-white text-stone-600 border-stone-200 hover:border-stone-400'
                }`}
                style={form.tag_ids.includes(tag.id) ? { backgroundColor: tag.colour, borderColor: tag.colour } : {}}
              >
                {tag.name}
              </button>
            ))}
          </div>
        </div>
      )}

      <div>
        <label className={lbl}>Pre-Trade Notes</label>
        <textarea rows={3} className={area} value={form.pre_trade_notes} onChange={set('pre_trade_notes')}
          placeholder="Why are you taking this trade? What's your thesis?" />
      </div>
      <div>
        <label className={lbl}>Post-Trade Notes</label>
        <textarea rows={3} className={area} value={form.post_trade_notes} onChange={set('post_trade_notes')}
          placeholder="How did it play out? What did price do?" />
      </div>
      <div>
        <label className={lbl}>Lessons Learned</label>
        <textarea rows={3} className={area} value={form.lessons_learned} onChange={set('lessons_learned')}
          placeholder="What will you do differently next time?" />
      </div>

      <div className="flex gap-3 pt-2">
        <button
          type="submit"
          disabled={saving}
          className="px-5 py-2 bg-stone-800 text-white text-sm rounded hover:bg-stone-700 disabled:opacity-50 transition-colors"
        >
          {saving ? 'Saving…' : 'Save Entry'}
        </button>
        <button type="button" onClick={onCancel}
          className="px-5 py-2 border border-stone-200 text-stone-600 text-sm rounded hover:bg-stone-50 transition-colors">
          Cancel
        </button>
      </div>
    </form>
  )
}
