import React, { useEffect, useState } from 'react'
import type { MonitoringTask } from './types'
import {
  createMonitoringTask,
  deleteMonitoringTask,
  fetchMonitoringTasks,
  updateMonitoringStatus,
} from './api'

export default function MonitoringPanel() {
  const [tasks, setTasks] = useState<MonitoringTask[]>([])
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({
    symbol: '',
    condition_type: 'PRICE_ABOVE',
    value: '',
    note: '',
  })

  const load = async () => {
    setLoading(true)
    try { setTasks(await fetchMonitoringTasks()) } finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!form.symbol || !form.value) return
    await createMonitoringTask({
      symbol: form.symbol.toUpperCase(),
      condition_type: form.condition_type,
      condition_params: { value: parseFloat(form.value) },
      note: form.note || undefined,
    })
    setShowForm(false)
    setForm({ symbol: '', condition_type: 'PRICE_ABOVE', value: '', note: '' })
    load()
  }

  const handlePause = async (task: MonitoringTask) => {
    const next = task.status === 'active' ? 'paused' : 'active'
    await updateMonitoringStatus(task.id, next)
    load()
  }

  const handleDelete = async (id: number) => {
    if (!confirm('Delete this monitoring task?')) return
    await deleteMonitoringTask(id)
    load()
  }

  const STATUS_COLOR: Record<string, string> = {
    active: '#3d7a4d',
    paused: '#888',
    cancelled: '#a63c3c',
    triggered: '#b07a2a',
  }

  return (
    <div className="monitoring-panel">
      <div className="panel-header">
        <span>Monitoring Tasks ({tasks.length})</span>
        <button className="btn btn--sm" onClick={() => setShowForm((p) => !p)}>
          {showForm ? 'Cancel' : '+ Add'}
        </button>
      </div>

      {showForm && (
        <form className="monitoring-form" onSubmit={handleCreate}>
          <input
            placeholder="Symbol (e.g. AAPL)"
            value={form.symbol}
            onChange={(e) => setForm({ ...form, symbol: e.target.value })}
            required
          />
          <select
            value={form.condition_type}
            onChange={(e) => setForm({ ...form, condition_type: e.target.value })}
          >
            <option value="PRICE_ABOVE">Price above</option>
            <option value="PRICE_BELOW">Price below</option>
            <option value="TECHNICAL_SIGNAL">Technical signal</option>
            <option value="VOLUME_SPIKE">Volume spike</option>
          </select>
          <input
            placeholder="Value"
            type="number"
            step="0.01"
            value={form.value}
            onChange={(e) => setForm({ ...form, value: e.target.value })}
            required
          />
          <input
            placeholder="Note (optional)"
            value={form.note}
            onChange={(e) => setForm({ ...form, note: e.target.value })}
          />
          <button type="submit" className="btn btn--primary">Create</button>
        </form>
      )}

      {loading ? (
        <div className="panel-loading">Loading…</div>
      ) : tasks.length === 0 ? (
        <div className="panel-empty">No monitoring tasks yet.</div>
      ) : (
        <ul className="monitoring-list">
          {tasks.map((t) => (
            <li key={t.id} className="monitoring-item">
              <div className="monitoring-left">
                <strong>{t.symbol}</strong>
                <span className="monitoring-condition">
                  {t.condition_type.replace(/_/g, ' ')} {t.condition_params.value?.toString()}
                </span>
                {t.note && <span className="monitoring-note">{t.note}</span>}
              </div>
              <div className="monitoring-right">
                <span
                  className="monitoring-status"
                  style={{ color: STATUS_COLOR[t.status] ?? '#666' }}
                >
                  {t.status}
                </span>
                <button
                  className="btn btn--xs"
                  onClick={() => handlePause(t)}
                >
                  {t.status === 'active' ? 'Pause' : 'Resume'}
                </button>
                <button
                  className="btn btn--xs btn--danger"
                  onClick={() => handleDelete(t.id)}
                >
                  ×
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
