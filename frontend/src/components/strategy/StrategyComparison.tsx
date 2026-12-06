/**
 * Phase 9 — Strategy Comparison
 * Side-by-side metrics for 2–5 completed runs.
 */
import React, { useState } from "react";
import { GitCompare, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { BacktestRun } from "@/routes/StrategyLab";

interface Props {
  runs: BacktestRun[];
}

const COMPARE_METRICS = [
  { key: "total_return_pct",          label: "Total Return %",      pct: true,  higher: true  },
  { key: "cagr_pct",                  label: "CAGR %",              pct: true,  higher: true  },
  { key: "sharpe_ratio",              label: "Sharpe",              pct: false, higher: true  },
  { key: "sortino_ratio",             label: "Sortino",             pct: false, higher: true  },
  { key: "calmar_ratio",              label: "Calmar",              pct: false, higher: true  },
  { key: "max_drawdown_pct",          label: "Max Drawdown %",      pct: true,  higher: false },
  { key: "win_rate_pct",              label: "Win Rate %",          pct: true,  higher: true  },
  { key: "profit_factor",             label: "Profit Factor",       pct: false, higher: true  },
  { key: "total_trades",              label: "Total Trades",        pct: false, higher: null  },
  { key: "avg_hold_days",             label: "Avg Hold (days)",     pct: false, higher: null  },
  { key: "consecutive_losses_max",    label: "Max Consec. Losses",  pct: false, higher: false },
];

export default function StrategyComparison({ runs }: Props) {
  const completed = runs.filter((r) => r.status === "completed");
  const [selected, setSelected] = useState<number[]>([]);
  const [results, setResults]   = useState<Record<string, Record<string, number | null>>[]>([]);
  const [loading, setLoading]   = useState(false);
  const [error, setError]       = useState<string | null>(null);

  const toggle = (id: number) =>
    setSelected((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 5 ? [...prev, id] : prev
    );

  const compare = async () => {
    if (selected.length < 2) { setError("Select at least 2 runs."); return; }
    setLoading(true); setError(null);
    try {
      const res = await api.post("/strategy-lab/backtest/compare", { run_ids: selected });
      setResults(res.data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Comparison failed.");
    } finally {
      setLoading(false);
    }
  };

  if (completed.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-center space-y-2">
        <GitCompare size={32} className="text-muted-foreground/40" />
        <p className="text-sm text-muted-foreground">No completed runs to compare yet.</p>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-5">
      <div>
        <h3 className="text-base font-semibold text-foreground">Compare Runs</h3>
        <p className="text-xs text-muted-foreground">Select 2–5 completed runs for a side-by-side view.</p>
      </div>

      {/* Run selector */}
      <div className="bg-surface border border-line rounded-lg p-3">
        <p className="label-eyebrow mb-2">Select runs to compare</p>
        <div className="flex flex-wrap gap-2">
          {completed.map((r) => (
            <button
              key={r.id}
              onClick={() => toggle(r.id)}
              className={cn(
                "text-xs px-2.5 py-1 rounded-md border transition-colors",
                selected.includes(r.id)
                  ? "bg-accent text-white border-accent"
                  : "border-line text-foreground hover:bg-surface-raised"
              )}
            >
              #{r.id} · {r.symbols.slice(0, 2).join("/")}
              {r.metrics.total_return_pct != null && (
                <span className={cn("ml-1 font-semibold", Number(r.metrics.total_return_pct) >= 0 ? "text-bull" : "text-bear")}>
                  {Number(r.metrics.total_return_pct) >= 0 ? "+" : ""}{Number(r.metrics.total_return_pct).toFixed(1)}%
                </span>
              )}
            </button>
          ))}
        </div>
        <button
          onClick={compare}
          disabled={loading || selected.length < 2}
          className="mt-3 flex items-center gap-1.5 px-3 py-1.5 bg-accent text-white text-xs font-medium rounded-md hover:bg-accent/90 disabled:opacity-50 transition-colors"
        >
          {loading ? <RefreshCw size={12} className="animate-spin" /> : <GitCompare size={12} />}
          Compare selected
        </button>
        {error && <p className="text-xs text-bear mt-1">{error}</p>}
      </div>

      {/* Comparison table */}
      {results.length > 0 && (
        <div className="bg-surface border border-line rounded-lg overflow-hidden">
          <table className="w-full text-xs">
            <thead className="bg-base border-b border-line">
              <tr>
                <th className="px-3 py-2 text-left text-muted-foreground font-medium">Metric</th>
                {results.map((r) => (
                  <th key={r.id as unknown as number} className="px-3 py-2 text-center font-medium text-foreground">
                    Run #{r.id as unknown as number}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {COMPARE_METRICS.map((m) => {
                const vals = results.map((r) => r.metrics?.[m.key] ?? null);
                const best = m.higher === null ? null
                  : m.higher
                    ? Math.max(...vals.filter((v): v is number => v != null))
                    : Math.min(...vals.filter((v): v is number => v != null));
                return (
                  <tr key={m.key} className="border-b border-line">
                    <td className="px-3 py-2 text-muted-foreground">{m.label}</td>
                    {vals.map((v, i) => {
                      const isBest = best != null && v === best;
                      return (
                        <td key={i} className={cn("px-3 py-2 text-center font-medium",
                          isBest ? "text-bull" : "text-foreground"
                        )}>
                          {v == null ? "—" : `${Number(v).toFixed(2)}${m.pct ? "%" : ""}`}
                          {isBest && <span className="ml-1 text-[9px]">✓</span>}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
