import React, { useEffect, useRef, useState } from 'react'
import type { Message } from './types'
import MessageBubble from './MessageBubble'

interface Props {
  messages: Message[]
  loading: boolean
  onSend: (text: string) => void
  thinking: boolean
}

const SUGGESTIONS = [
  'What is the current market regime?',
  'Show me my portfolio overview',
  'Assess risk for AAPL',
  'What are my recent journal patterns?',
  'Scan for momentum stocks',
]

export default function ChatWindow({ messages, loading, onSend, thinking }: Props) {
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, thinking])

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    const text = input.trim()
    if (!text) return
    setInput('')
    onSend(text)
  }

  return (
    <div className="chat-window">
      <div className="chat-messages">
        {messages.length === 0 && !loading && (
          <div className="chat-empty">
            <p className="chat-empty-title">SwingPilot AI</p>
            <p className="chat-empty-sub">Your autonomous trading intelligence.</p>
            <div className="chat-suggestions">
              {SUGGESTIONS.map((s) => (
                <button key={s} className="chat-suggestion" onClick={() => onSend(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} />
        ))}
        {thinking && (
          <div className="msg-bubble msg-bubble--assistant">
            <div className="msg-role">SwingPilot AI</div>
            <div className="msg-thinking">
              <span />
              <span />
              <span />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form className="chat-input-row" onSubmit={handleSubmit}>
        <input
          className="chat-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about markets, your portfolio, risk, or trade ideas…"
          disabled={thinking}
        />
        <button
          className="chat-send"
          type="submit"
          disabled={!input.trim() || thinking}
        >
          Send
        </button>
      </form>
    </div>
  )
}
