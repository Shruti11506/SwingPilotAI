/**
 * Phase 9 — Strategy Research Assistant
 * AI interprets completed backtest results.
 * AI NEVER recalculates financial figures — it only interprets pre-computed metrics.
 */
import React, { useState } from "react";
import { RefreshCw, Send, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { BacktestRun } from "@/routes/StrategyLab";

interface Props {
  runs: BacktestRun[];
}

type Message = {
  role: "user" | "assistant";
  content: string;
  runId?: number;
};

export default function ResearchAssistant({ runs }: Props) {
  const completed = runs.filter((r) => r.status === "completed");
  const [selectedRunId, setSelectedRunId] = useState<number | "">("");
  const [question, setQuestion]           = useState("");
  const [messages, setMessages]           = useState<Message[]>([]);
  const [loading, setLoading]             = useState(false);

  const send = async () => {
    if (!question.trim() || !selectedRunId) return;
    const q = question.trim();
    setMessages((prev) => [...prev, { role: "user", content: q, runId: Number(selectedRunId) }]);
    setQuestion("");
    setLoading(true);
    try {
      const res = await api.post("/strategy-lab/research/analyse", {
        run_id: Number(selectedRunId),
        question: q,
      });
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: res.data.analysis, runId: Number(selectedRunId) },
      ]);
    } catch (e: unknown) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Error: ${e instanceof Error ? e.message : "Request failed."}` },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const SUGGESTIONS = [
    "What are the main weaknesses of this strategy?",
    "Is the win rate sustainable given the profit factor?",
    "How does this strategy compare to a simple buy-and-hold?",
    "What market conditions would this strategy struggle in?",
    "Suggest improvements to reduce the maximum drawdown.",
  ];

  if (completed.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-center space-y-2">
        <Sparkles size={32} className="text-muted-foreground/40" />
        <p className="text-sm text-muted-foreground">No completed backtests to analyse yet.</p>
        <p className="text-xs text-muted-foreground">Run a backtest first, then ask the AI to interpret the results.</p>
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto flex flex-col h-[calc(100vh-220px)]">
      <div className="mb-4">
        <h3 className="text-base font-semibold text-foreground">Research Assistant</h3>
        <p className="text-xs text-muted-foreground">
          AI interprets pre-computed backtest metrics. It never recalculates financial figures.
        </p>
      </div>

      {/* Run selector */}
      <div className="mb-3">
        <label className="label-eyebrow">Select completed run</label>
        <select
          value={selectedRunId}
          onChange={(e) => setSelectedRunId(e.target.value as number | "")}
          className="field mt-1"
        >
          <option value="">Choose a run…</option>
          {completed.map((r) => (
            <option key={r.id} value={r.id}>
              Run #{r.id} — {r.symbols.join(", ")} ({r.start_date} → {r.end_date})
              {r.metrics.total_return_pct != null
                ? ` · ${Number(r.metrics.total_return_pct).toFixed(1)}% return`
                : ""}
            </option>
          ))}
        </select>
      </div>

      {/* Chat */}
      <div className="flex-1 overflow-y-auto space-y-3 mb-3 bg-base rounded-lg p-3 border border-line">
        {messages.length === 0 ? (
          <div className="space-y-2">
            <p className="text-xs text-muted-foreground">Start by selecting a run and asking a question. Suggestions:</p>
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                onClick={() => setQuestion(s)}
                className="block w-full text-left text-xs text-accent hover:text-accent/80 hover:bg-accent-soft px-2 py-1.5 rounded transition-colors"
              >
                {s}
              </button>
            ))}
          </div>
        ) : (
          messages.map((m, i) => (
            <div key={i} className={cn("flex gap-2", m.role === "user" ? "justify-end" : "justify-start")}>
              {m.role === "assistant" && (
                <div className="w-6 h-6 rounded-full bg-accent-soft flex items-center justify-center shrink-0 mt-0.5">
                  <Sparkles size={10} className="text-accent" />
                </div>
              )}
              <div
                className={cn(
                  "max-w-[85%] rounded-lg px-3 py-2 text-xs",
                  m.role === "user"
                    ? "bg-accent text-white"
                    : "bg-surface border border-line text-foreground"
                )}
              >
                <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>
                {m.runId && m.role === "user" && (
                  <p className="text-[9px] text-white/60 mt-1">Run #{m.runId}</p>
                )}
              </div>
            </div>
          ))
        )}
        {loading && (
          <div className="flex gap-2">
            <div className="w-6 h-6 rounded-full bg-accent-soft flex items-center justify-center shrink-0">
              <RefreshCw size={10} className="animate-spin text-accent" />
            </div>
            <div className="bg-surface border border-line rounded-lg px-3 py-2">
              <div className="flex gap-1">
                {[0, 1, 2].map((i) => (
                  <span key={i} className="w-1.5 h-1.5 rounded-full bg-muted-foreground animate-bounce"
                    style={{ animationDelay: `${i * 0.15}s` }} />
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Input */}
      <div className="flex gap-2">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
          placeholder={selectedRunId ? "Ask about this backtest…" : "Select a run first…"}
          disabled={!selectedRunId || loading}
          className="field flex-1"
        />
        <button
          onClick={send}
          disabled={!question.trim() || !selectedRunId || loading}
          className="flex items-center gap-1.5 px-3 py-2 bg-accent text-white text-xs font-medium rounded-md hover:bg-accent/90 disabled:opacity-50 transition-colors shrink-0"
        >
          {loading ? <RefreshCw size={12} className="animate-spin" /> : <Send size={12} />}
          Ask
        </button>
      </div>
    </div>
  );
}
