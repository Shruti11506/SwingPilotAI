import React from 'react'
import type { Conversation } from './types'

interface Props {
  conversations: Conversation[]
  activeId: number | null
  onSelect: (id: number) => void
  onNew: () => void
  onDelete: (id: number) => void
}

export default function ConversationList({
  conversations,
  activeId,
  onSelect,
  onNew,
  onDelete,
}: Props) {
  return (
    <aside className="agent-sidebar">
      <div className="sidebar-header">
        <span className="sidebar-title">Conversations</span>
        <button className="btn-icon" onClick={onNew} title="New conversation">＋</button>
      </div>
      <ul className="conv-list">
        {conversations.length === 0 && (
          <li className="conv-empty">No conversations yet</li>
        )}
        {conversations.map((c) => (
          <li
            key={c.id}
            className={`conv-item${c.id === activeId ? ' conv-item--active' : ''}`}
            onClick={() => onSelect(c.id)}
          >
            <span className="conv-title">{c.title ?? 'Untitled'}</span>
            <span className="conv-count">{c.message_count}</span>
            <button
              className="conv-delete"
              title="Delete"
              onClick={(e) => { e.stopPropagation(); onDelete(c.id) }}
            >
              ×
            </button>
          </li>
        ))}
      </ul>
    </aside>
  )
}
