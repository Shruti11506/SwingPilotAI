import React, { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import ConversationList from '@/components/agent/ConversationList'
import ChatWindow from '@/components/agent/ChatWindow'
import MonitoringPanel from '@/components/agent/MonitoringPanel'
import type { Conversation, Message } from '@/components/agent/types'
import {
  deleteConversation,
  fetchConversations,
  fetchMessages,
  sendChat,
} from '@/components/agent/api'
import './Agent.css'

type Panel = 'chat' | 'monitoring'

// ---------------------------------------------------------------------------
// Navigation intent detection
// ---------------------------------------------------------------------------

/** Map of bare keyword patterns → route path + display label.
 *  Order matters: more specific patterns first. */
const NAV_ROUTES: { pattern: RegExp; path: string; label: string }[] = [
  { pattern: /^(technical\s*analysis|technical|ta)$/i,                                                        path: '/technical-analysis',  label: 'Technical Analysis' },
  { pattern: /^(fundamental[s]?\s*(and|&|\/|\+)?\s*news?|fundamental[s]?|f&n|funda|fn)$/i,                   path: '/fundamental-news',    label: 'Fundamental & News' },
  { pattern: /^(market\s*intelligence|market\s*intel|market\s*overview|market\s*intelli)$/i,                  path: '/market-intelligence', label: 'Market Intelligence' },
  { pattern: /^(stock\s*scanner|scanner|scan\s*stocks?|scan)$/i,                                              path: '/scanner',             label: 'Stock Scanner' },
  { pattern: /^(portfolio|my\s*portfolio)$/i,                                                                 path: '/portfolio',           label: 'Portfolio' },
  { pattern: /^(risk\s*management|risk\s*mgmt|risk)$/i,                                                      path: '/risk',                label: 'Risk Management' },
  { pattern: /^(strategy\s*lab|strategy|backtest|back\s*test)$/i,                                             path: '/strategy-lab',        label: 'Strategy Lab' },
  { pattern: /^(trading\s*journal|trade\s*journal|journal)$/i,                                                path: '/journal',             label: 'Trading Journal' },
  { pattern: /^(overview|home|dashboard)$/i,                                                                  path: '/',                    label: 'Overview' },
  { pattern: /^(ai\s*trade\s*research|ai\s*research|trade\s*research|trade\s*analysis|research)$/i,          path: '/ai-research',         label: 'AI Trade Research' },
]

/**
 * Context words that indicate a query rather than bare navigation.
 * Note: "stock" is intentionally excluded — "stock scanner" is a valid nav phrase.
 */
const CONTEXT_INDICATORS = /\b(of|for|about|show|get|give|what|analyse|analyze|check|tell|report|data|nse|bse|\.ns|\.bo)\b|\d/i

/**
 * Returns a nav route if the message is a bare section keyword with no query context.
 * Rules:
 *  - Must match a known section pattern
 *  - Must be short (≤ 4 words)
 *  - Must NOT contain context indicators (prepositions, question words, tickers)
 */
function detectNavIntent(text: string): { path: string; label: string } | null {
  const trimmed = text.trim()

  // Too long to be a bare keyword
  if (trimmed.split(/\s+/).length > 4) return null

  // Contains context indicators → treat as a query, not navigation
  if (CONTEXT_INDICATORS.test(trimmed)) return null

  for (const { pattern, path, label } of NAV_ROUTES) {
    if (pattern.test(trimmed)) return { path, label }
  }
  return null
}

// ---------------------------------------------------------------------------
// Stock-specific routing intent
// ---------------------------------------------------------------------------

const STOCK_SECTION_ROUTES: {
  pattern: RegExp
  path: string
  label: string
}[] = [
  { pattern: /\b(fundamental[s]?(\s*(and|&)\s*news?)?|funda|fn|f&n)\b/i,            path: '/fundamental-news',    label: 'Fundamental & News' },
  { pattern: /\b(technical\s*analysis|technical|ta|chart)\b/i,                       path: '/technical-analysis',  label: 'Technical Analysis' },
  { pattern: /\b(risk(\s*(management|assessment|mgmt))?|position\s*size|position\s*sizing)\b/i, path: '/risk', label: 'Risk Management' },
  { pattern: /\b(scan(ner)?|scan\s*stocks?)\b/i,                                     path: '/scanner',             label: 'Stock Scanner' },
  { pattern: /\b(ai\s*trade\s*research|trade\s*research|ai\s*research|research)\b/i, path: '/ai-research',      label: 'AI Trade Research' },
]

const COMPANY_TO_TICKER: Record<string, string> = {
  reliance:               'RELIANCE',
  'reliance industries':  'RELIANCE',
  tcs:                    'TCS',
  'tata consultancy':     'TCS',
  infosys:                'INFY',
  infy:                   'INFY',
  wipro:                  'WIPRO',
  hdfc:                   'HDFCBANK',
  'hdfc bank':            'HDFCBANK',
  hdfcbank:               'HDFCBANK',
  icici:                  'ICICIBANK',
  'icici bank':           'ICICIBANK',
  icicibank:              'ICICIBANK',
  sbi:                    'SBIN',
  'state bank':           'SBIN',
  kotak:                  'KOTAKBANK',
  'kotak bank':           'KOTAKBANK',
  kotakbank:              'KOTAKBANK',
  axis:                   'AXISBANK',
  'axis bank':            'AXISBANK',
  axisbank:               'AXISBANK',
  bajaj:                  'BAJFINANCE',
  'bajaj finance':        'BAJFINANCE',
  bajajfinance:           'BAJFINANCE',
  'bajaj finserv':        'BAJAJFINSV',
  bajajfinsv:             'BAJAJFINSV',
  titan:                  'TITAN',
  nestle:                 'NESTLEIND',
  nestleind:              'NESTLEIND',
  maruti:                 'MARUTI',
  'maruti suzuki':        'MARUTI',
  sunpharma:              'SUNPHARMA',
  'sun pharma':           'SUNPHARMA',
  drreddy:                'DRREDDY',
  'dr reddy':             'DRREDDY',
  'dr. reddy':            'DRREDDY',
  coal:                   'COALINDIA',
  coalindia:              'COALINDIA',
  'coal india':           'COALINDIA',
  ongc:                   'ONGC',
  ntpc:                   'NTPC',
  powergrid:              'POWERGRID',
  'power grid':           'POWERGRID',
  ltim:                   'LTIM',
  'l&t':                  'LT',
  lt:                     'LT',
  larsen:                 'LT',
  ultratech:              'ULTRACEMCO',
  'ultratech cement':     'ULTRACEMCO',
  'asian paints':         'ASIANPAINT',
  asianpaint:             'ASIANPAINT',
  'hindustan unilever':   'HINDUNILVR',
  hul:                    'HINDUNILVR',
  hindunilvr:             'HINDUNILVR',
  adani:                  'ADANIENT',
  'adani enterprises':    'ADANIENT',
  adanient:               'ADANIENT',
  'adani ports':          'ADANIPORTS',
  adaniports:             'ADANIPORTS',
  'adani green':          'ADANIGREEN',
  adanigreen:             'ADANIGREEN',
  tatapower:              'TATAPOWER',
  'tata power':           'TATAPOWER',
  tatamotors:             'TATAMOTORS',
  'tata motors':          'TATAMOTORS',
  tatasteel:              'TATASTEEL',
  'tata steel':           'TATASTEEL',
  'tata consumer':        'TATACONSUM',
  tataconsum:             'TATACONSUM',
  hcltech:                'HCLTECH',
  'hcl tech':             'HCLTECH',
  'hcl technologies':     'HCLTECH',
  techm:                  'TECHM',
  'tech mahindra':        'TECHM',
  bpcl:                   'BPCL',
  ioc:                    'IOC',
  'indian oil':           'IOC',
  gail:                   'GAIL',
  cipla:                  'CIPLA',
  dmart:                  'DMART',
  'avenue supermarts':    'DMART',
  zomato:                 'ZOMATO',
  nifty:                  'NIFTY50',
  'nifty 50':             'NIFTY50',
  nifty50:                'NIFTY50',
  sensex:                 'SENSEX',
  banknifty:              'BANKNIFTY',
  'bank nifty':           'BANKNIFTY',
}

const STOCK_PREPOSITION = /\b(of|for|on|in)\b/i

function detectStockRouteIntent(
  text: string,
): { path: string; label: string; symbol: string } | null {
  const trimmed = text.trim()

  // Strip leading filler words once before the loop
  const withoutFiller = trimmed.replace(
    /^(?:(?:give|show|get|fetch|pull|run|do|can\s+you|please|now)\s+(?:me\s+)?|(?:me\s+)?)+/i,
    '',
  )

  for (const { pattern, path, label } of STOCK_SECTION_ROUTES) {
    const src = pattern.source
    const prepSrc = STOCK_PREPOSITION.source
    const combined = new RegExp(
      `(?:^|\\s)(${src})\\s*(?:${prepSrc}\\s*)?(\\w[\\w\\s.&-]{0,38})$`,
      'i',
    )
    const sectionMatch = withoutFiller.match(combined)
    if (!sectionMatch) continue

    const rawStock = sectionMatch[sectionMatch.length - 1].trim()
    if (!rawStock) continue

    const symbol =
      COMPANY_TO_TICKER[rawStock.toLowerCase()] ?? rawStock.toUpperCase().replace(/\s+/g, '')

    if (!/^[A-Z0-9&]{1,15}$/i.test(symbol)) continue

    return { path, label, symbol }
  }

  return null
}

export default function Agent() {
  const navigate = useNavigate()
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeId, setActiveId] = useState<number | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [thinking, setThinking] = useState(false)
  const [panel, setPanel] = useState<Panel>('chat')

  // Load conversations list
  const loadConversations = useCallback(async () => {
    try {
      const list = await fetchConversations()
      setConversations(list)
    } catch {
      /* ignore */
    }
  }, [])

  useEffect(() => { loadConversations() }, [loadConversations])

  // Load messages when active conversation changes
  useEffect(() => {
    if (activeId == null) {
      setMessages([])
      return
    }
    fetchMessages(activeId)
      .then(setMessages)
      .catch(() => setMessages([]))
  }, [activeId])

  const handleNew = () => {
    setActiveId(null)
    setMessages([])
  }

  const handleSelectConversation = (id: number) => {
    setActiveId(id)
  }

  const handleDelete = async (id: number) => {
    if (!confirm('Delete this conversation?')) return
    await deleteConversation(id)
    if (activeId === id) {
      setActiveId(null)
      setMessages([])
    }
    loadConversations()
  }

  const handleSend = async (text: string) => {
    // --- Stock-specific routing intent check (higher priority) ---
    const stockTarget = detectStockRouteIntent(text)
    if (stockTarget) {
      const userMsg: Message = {
        id: Date.now() - 1,
        conversation_id: activeId ?? 0,
        role: 'user',
        content: text,
        intent: null,
        tool_calls: null,
        context_snapshot: null,
        created_at: new Date().toISOString(),
      }
      const navMsg: Message = {
        id: Date.now(),
        conversation_id: activeId ?? 0,
        role: 'assistant',
        content: `Opening **${stockTarget.label}** for **${stockTarget.symbol}**…`,
        intent: 'navigation',
        tool_calls: null,
        context_snapshot: null,
        created_at: new Date().toISOString(),
      }
      setMessages((prev) => [...prev, userMsg, navMsg])
      setTimeout(
        () => navigate(`${stockTarget.path}?symbol=${encodeURIComponent(stockTarget.symbol)}`),
        400,
      )
      return
    }

    // --- Bare-keyword navigation intent check ---
    const navTarget = detectNavIntent(text)
    if (navTarget) {
      // Show a brief assistant message then navigate
      const navMsg: Message = {
        id: Date.now(),
        conversation_id: activeId ?? 0,
        role: 'assistant',
        content: `Navigating to **${navTarget.label}**…`,
        intent: 'navigation',
        tool_calls: null,
        context_snapshot: null,
        created_at: new Date().toISOString(),
      }
      // Add user bubble first
      const userMsg: Message = {
        id: Date.now() - 1,
        conversation_id: activeId ?? 0,
        role: 'user',
        content: text,
        intent: null,
        tool_calls: null,
        context_snapshot: null,
        created_at: new Date().toISOString(),
      }
      setMessages((prev) => [...prev, userMsg, navMsg])
      // Brief delay so user sees the message, then navigate
      setTimeout(() => navigate(navTarget.path), 400)
      return
    }

    // --- Normal chat flow ---
    const tempMsg: Message = {
      id: Date.now(),
      conversation_id: activeId ?? 0,
      role: 'user',
      content: text,
      intent: null,
      tool_calls: null,
      context_snapshot: null,
      created_at: new Date().toISOString(),
    }
    setMessages((prev) => [...prev, tempMsg])
    setThinking(true)

    try {
      const resp = await sendChat(text, activeId ?? undefined)

      if (!activeId || activeId !== resp.conversation_id) {
        setActiveId(resp.conversation_id)
      }

      const msgs = await fetchMessages(resp.conversation_id)
      setMessages(msgs)
      loadConversations()
    } catch (err) {
      const errMsg: Message = {
        id: Date.now() + 1,
        conversation_id: activeId ?? 0,
        role: 'assistant',
        content: '⚠️ Failed to get a response. Please try again.',
        intent: null,
        tool_calls: null,
        context_snapshot: null,
        created_at: new Date().toISOString(),
      }
      setMessages((prev) => [...prev, errMsg])
    } finally {
      setThinking(false)
    }
  }

  return (
    <div className="agent-layout">
      {/* Sidebar */}
      <ConversationList
        conversations={conversations}
        activeId={activeId}
        onSelect={handleSelectConversation}
        onNew={handleNew}
        onDelete={handleDelete}
      />

      {/* Main area */}
      <div className="agent-main">
        {/* Top tabs */}
        <div className="agent-tabs" role="tablist" aria-label="AI Agent panels">
          <button
            type="button"
            role="tab"
            aria-selected={panel === 'chat'}
            className={`agent-tab${panel === 'chat' ? ' agent-tab--active' : ''}`}
            onClick={() => setPanel('chat')}
          >
            Chat
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={panel === 'monitoring'}
            className={`agent-tab${panel === 'monitoring' ? ' agent-tab--active' : ''}`}
            onClick={() => setPanel('monitoring')}
          >
            Monitoring
          </button>
        </div>

        {/* Panel content */}
        {panel === 'chat' && (
          <ChatWindow
            messages={messages}
            loading={false}
            onSend={handleSend}
            thinking={thinking}
          />
        )}
        {panel === 'monitoring' && <MonitoringPanel />}
      </div>
    </div>
  )
}
