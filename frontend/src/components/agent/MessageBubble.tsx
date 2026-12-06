import React, { useState } from 'react'
import type { Message } from './types'

interface Props {
  message: Message
}

const VERDICT_COLOR: Record<string, string> = {
  PASS: '#2e7d4f',
  CAUTION: '#c9961e',
  FAIL: '#c0392b',
}

// ─── Lightweight markdown renderer — Sage & Ivory theme ─────────────────────

function renderInline(text: string): React.ReactNode[] {
  const parts: React.ReactNode[] = []
  const regex = /(\*\*(.+?)\*\*|\*(.+?)\*|`(.+?)`)/g
  let last = 0
  let m: RegExpExecArray | null
  let key = 0
  while ((m = regex.exec(text)) !== null) {
    if (m.index > last) parts.push(text.slice(last, m.index))
    if (m[2]) parts.push(<strong key={key++} style={{ color: '#27322a', fontWeight: 650 }}>{m[2]}</strong>)
    else if (m[3]) parts.push(<em key={key++}>{m[3]}</em>)
    else if (m[4]) parts.push(
      <code key={key++} style={{
        background: '#edf0e8',
        color: '#3c5a46',
        padding: '1px 5px',
        borderRadius: 3,
        fontSize: '0.88em',
        fontFamily: 'monospace',
      }}>{m[4]}</code>
    )
    last = m.index + m[0].length
  }
  if (last < text.length) parts.push(text.slice(last))
  return parts
}

function MarkdownMessage({ content }: { content: string }) {
  const lines = content.split('\n')
  const nodes: React.ReactNode[] = []
  let i = 0
  let key = 0

  while (i < lines.length) {
    const line = lines[i]

    // Horizontal rule ---
    if (/^---+$/.test(line.trim())) {
      nodes.push(
        <hr key={key++} style={{
          border: 'none',
          borderTop: '1px solid #e8e3d8',
          margin: '14px 0',
        }} />
      )
      i++; continue
    }

    // ## Heading
    if (line.startsWith('## ')) {
      nodes.push(
        <h3 key={key++} style={{
          fontSize: '0.9rem',
          fontWeight: 700,
          color: '#4a6b55',
          margin: '16px 0 6px',
          letterSpacing: 0.2,
          textTransform: 'uppercase' as const,
        }}>
          {renderInline(line.slice(3))}
        </h3>
      )
      i++; continue
    }

    // # Heading
    if (line.startsWith('# ')) {
      nodes.push(
        <h2 key={key++} style={{
          fontSize: '1rem',
          fontWeight: 700,
          color: '#27322a',
          margin: '14px 0 6px',
        }}>
          {renderInline(line.slice(2))}
        </h2>
      )
      i++; continue
    }

    // Table: lines starting with |
    if (line.startsWith('|')) {
      const tableLines: string[] = []
      while (i < lines.length && lines[i].startsWith('|')) {
        tableLines.push(lines[i])
        i++
      }
      const rows = tableLines.filter(l => !/^\|[-| :]+\|$/.test(l.trim()))
      const parseRow = (l: string) => l.split('|').slice(1, -1).map(c => c.trim())
      const headers = parseRow(rows[0] || '')
      const dataRows = rows.slice(1)

      nodes.push(
        <div key={key++} style={{ overflowX: 'auto', margin: '8px 0' }}>
          <table style={{
            width: '100%',
            borderCollapse: 'collapse',
            fontSize: '0.875rem',
            border: '1px solid #e8e3d8',
            borderRadius: 6,
            overflow: 'hidden',
          }}>
            <thead>
              <tr style={{ background: '#edf0e8' }}>
                {headers.map((h, hi) => (
                  <th key={hi} style={{
                    padding: '8px 12px',
                    textAlign: 'left',
                    color: '#3c5a46',
                    fontWeight: 650,
                    fontSize: '0.8rem',
                    textTransform: 'uppercase' as const,
                    letterSpacing: 0.3,
                    borderBottom: '1px solid #d2d9c9',
                    whiteSpace: 'nowrap' as const,
                  }}>
                    {renderInline(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {dataRows.map((row, ri) => {
                const cells = parseRow(row)
                return (
                  <tr key={ri} style={{ background: ri % 2 === 0 ? '#ffffff' : '#faf9f6' }}>
                    {cells.map((cell, ci) => (
                      <td key={ci} style={{
                        padding: '7px 12px',
                        borderBottom: '1px solid #ede9e0',
                        color: ci === 0 ? '#27322a' : '#55615a',
                        fontWeight: ci === 0 ? 500 : 400,
                      }}>
                        {renderInline(cell)}
                      </td>
                    ))}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )
      continue
    }

    // Bullet list - or *
    if (/^[-*] /.test(line)) {
      const items: string[] = []
      while (i < lines.length && /^[-*] /.test(lines[i])) {
        items.push(lines[i].slice(2))
        i++
      }
      nodes.push(
        <ul key={key++} style={{ margin: '6px 0', padding: 0, listStyle: 'none' }}>
          {items.map((item, ii) => (
            <li key={ii} style={{
              display: 'flex',
              gap: 8,
              marginBottom: 5,
              color: '#55615a',
              fontSize: '0.88rem',
              lineHeight: 1.5,
            }}>
              <span style={{ color: '#4a6b55', flexShrink: 0, fontWeight: 700, marginTop: 1 }}>·</span>
              <span>{renderInline(item)}</span>
            </li>
          ))}
        </ul>
      )
      continue
    }

    // ⚠️ Warning line
    if (line.startsWith('⚠️')) {
      nodes.push(
        <div key={key++} style={{
          background: '#fdf6e3',
          border: '1px solid #e6c47a',
          borderRadius: 6,
          padding: '8px 12px',
          margin: '8px 0',
          color: '#7a5c10',
          fontSize: '0.86rem',
          lineHeight: 1.5,
        }}>
          {renderInline(line)}
        </div>
      )
      i++; continue
    }

    // Italic *note* line
    if (/^\*[^*]/.test(line) && line.endsWith('*')) {
      nodes.push(
        <p key={key++} style={{
          color: '#9e8f7a',
          fontSize: '0.82rem',
          margin: '4px 0',
          fontStyle: 'italic',
        }}>
          {renderInline(line)}
        </p>
      )
      i++; continue
    }

    // Empty line = small spacer
    if (line.trim() === '') {
      nodes.push(<div key={key++} style={{ height: 4 }} />)
      i++; continue
    }

    // Normal paragraph
    nodes.push(
      <p key={key++} style={{
        color: '#3d342a',
        margin: '3px 0',
        lineHeight: 1.6,
        fontSize: '0.9rem',
      }}>
        {renderInline(line)}
      </p>
    )
    i++
  }

  return <div>{nodes}</div>
}

// ─── Component ───────────────────────────────────────────────────────────────

export default function MessageBubble({ message }: Props) {
  const [showTools, setShowTools] = useState(false)
  const isUser = message.role === 'user'
  const critic = (message.context_snapshot?.critic ?? null) as {
    verdict: string; confidence: number; issues: string[]
  } | null

  return (
    <div className={`msg-bubble msg-bubble--${message.role}`}>
      <div className="msg-role">{isUser ? 'You' : 'SwingPilot AI'}</div>

      {isUser
        ? <div className="msg-content">{message.content}</div>
        : <div className="msg-content" style={{ whiteSpace: 'normal' }}>
            <MarkdownMessage content={message.content} />
          </div>
      }

      {!isUser && message.intent && (
        <div className="msg-meta">
          <span className="msg-intent">{message.intent.replace(/_/g, ' ')}</span>
          {critic && (
            <span
              className="msg-verdict"
              style={{ color: VERDICT_COLOR[critic.verdict] ?? '#666' }}
            >
              {critic.verdict} · {Math.round(critic.confidence * 100)}%
            </span>
          )}
          {message.tool_calls && message.tool_calls.length > 0 && (
            <button
              className="msg-tools-toggle"
              onClick={() => setShowTools((p) => !p)}
            >
              {showTools ? 'Hide' : 'Show'} tools ({message.tool_calls.length})
            </button>
          )}
        </div>
      )}

      {showTools && message.tool_calls && (
        <div className="msg-tools">
          {message.tool_calls.map((tc, i) => (
            <div key={i} className={`tool-call${tc.error ? ' tool-call--error' : ''}`}>
              <strong>{tc.tool}</strong>
              {tc.error
                ? <span className="tool-error"> ✗ {tc.error}</span>
                : <span className="tool-ok"> ✓ {tc.duration_ms}ms</span>
              }
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
