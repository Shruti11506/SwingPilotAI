/**
 * Phase 9 — Backtest Results
 * Shows list of runs, metrics for the selected run, equity curve, and trade table.
 * All numbers come directly from the deterministic engine — never recalculated here.
 */
import React, { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { BacktestRun } from "@/routes/StrategyLab";

interface Props {
  runs: BacktestRun[];
  onRefresh: () => void;
}

type Trade = {
  id: number;
  symbol: string;
  entry_date: string;
  exit_date: string | null;
  entry_price: number;
  exit_price: number | null;
  qty: number;
  pnl: number | null;
  pnl_pct: number | null;
  exit_reason: string | null;
  mae_pct: number | null;
  mfe_pct: number | null;
};

type EquityPoint = { date: string; equity: number; benchmark: number | null };

export default function BacktestResults({ runs, onRefresh }: Props) {
  const [selected, setSelected]       = useState<BacktestRun | null>(null);
  const [trades, setTrades]           = useState<Trade[]>([]);
  const [equity, setEquity]           = useState<EquityPoint[]>([]);
  const [loading, setLoading]         = useState(false);
  const [polling, setPolling]         = useState(false);
  const pollRef                       = useRef<ReturnType<typeof setInterval> | null>(null);

  const loadRun = async (run: BacktestRun) => {
    setSelected(run);
    setLoading(true);
    try {
      const [t, e] = await Promise.all([
        api.get(`/strategy-lab/backtest/runs/${run.id}/trades`),
        api.get(`/strategy-lab/backtest/runs/${run.id}/equity`),
      ]);
      setTrades(t.data.trades);
      setEquity(e.data.equity_curve);
    } finally {
      setLoading(false);
    }
  };

  // Poll runs that are pending/running
  useEffect(() => {
    const needsPoll = runs.some((r) => r.status === "pending" || r.status === "running");
    if (needsPoll && !pollRef.current) {
      setPolling(true);
      pollRef.current = setInterval(() => { onRefresh(); }, 3000);
    } else if (!needsPoll && pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
      setPolling(false);
    }
    return () => {
      if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; }
    };
  }, [runs, onRefresh]);

  if (runs.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-center space-y-2">
        <TrendingUp size={32} className="text-muted-foreground/40" />
        <p className="text-sm text-muted-foreground">No backtest runs yet.</p>
        <p className="text-xs text-muted-foreground">Configure and run a backtest in the Backtest Config tab.</p>
      </div>
    );
  }

  return (
    <div className="flex gap-5 h-full">
      {/* Run list */}
      <div className="w-56 shrink-0 space-y-1">
        <div className="flex items-center justify-between mb-2">
          <span className="label-eyebrow">Runs</span>
          <div className="flex items-center gap-1">
            {polling && <RefreshCw size={10} className="animate-spin text-accent" />}
            <button onClick={onRefresh} className="text-[10px] text-muted-foreground hover:text-foreground">Refresh</button>
          </div>
        </div>
        {runs.map((r) => (
          <RunCard key={r.id} run={r} selected={selected?.id === r.id} onClick={() => loadRun(r)} />
        ))}
      </div>

      {/* Detail */}
      <div className="flex-1 overflow-y-auto space-y-5">
        {!selected ? (
          <p className="text-xs text-muted-foreground">Select a run on the left to view results.</p>
        ) : loading ? (
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <RefreshCw size={14} className="animate-spin" /> Loading results…
          </div>
        ) : selected.status === "failed" ? (
          <div className="bg-bear/10 border border-bear/20 text-bear text-xs rounded-md px-3 py-2 flex items-center gap-2">
            <AlertCircle size={12} /> {selected.error_message ?? "Backtest failed."}
          </div>
        ) : selected.status !== "completed" ? (
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <RefreshCw size={12} className="animate-spin text-accent" />
            Run is {selected.status}… results will appear when complete.
          </div>
        ) : (
          <>
            <MetricsGrid metrics={selected.metrics} bench={selected.benchmark_metrics} />
            <EquityChart equity={equity} initialCapital={selected.initial_capital} />
            <TradeTable trades={trades} />
          </>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Run card
// ---------------------------------------------------------------------------

function RunCard({ run, selected, onClick }: { run: BacktestRun; selected: boolean; onClick: () => void }) {
  const statusColor = {
    pending:   "text-muted-foreground",
    running:   "text-accent",
    completed: "text-bull",
    failed:    "text-bear",
  }[run.status];

  return (
    <button
      onClick={onClick}
      className={cn(
        "w-full text-left p-2.5 rounded-md border transition-all duration-200 hover:-translate-y-0.5 hover:shadow-sm",
        selected ? "border-accent bg-accent-soft" : "border-line bg-surface hover:bg-surface-raised"
      )}
    >
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-foreground">Run #{run.id}</span>
        <span className={cn("text-[10px] font-medium", statusColor)}>{run.status}</span>
      </div>
      <div className="text-[10px] text-muted-foreground mt-0.5 truncate">
        {run.symbols.slice(0, 3).join(", ")}{run.symbols.length > 3 ? ` +${run.symbols.length - 3}` : ""}
      </div>
      <div className="text-[10px] text-muted-foreground">
        {run.start_date} → {run.end_date}
      </div>
      {run.status === "completed" && run.metrics.total_return_pct != null && (
        <div className={cn("text-xs font-semibold mt-1", Number(run.metrics.total_return_pct) >= 0 ? "text-bull" : "text-bear")}>
          {Number(run.metrics.total_return_pct) >= 0 ? "+" : ""}{Number(run.metrics.total_return_pct).toFixed(1)}%
        </div>
      )}
    </button>
  );
}

// ---------------------------------------------------------------------------
// Metrics grid
// ---------------------------------------------------------------------------

const METRIC_GROUPS = [
  {
    label: "Returns",
    metrics: [
      { key: "total_return_pct",         label: "Total Return",    pct: true  },
      { key: "cagr_pct",                 label: "CAGR",            pct: true  },
      { key: "annualised_volatility_pct",label: "Ann. Volatility", pct: true  },
    ],
  },
  {
    label: "Risk-Adjusted",
    metrics: [
      { key: "sharpe_ratio",  label: "Sharpe",  pct: false },
      { key: "sortino_ratio", label: "Sortino", pct: false },
      { key: "calmar_ratio",  label: "Calmar",  pct: false },
    ],
  },
  {
    label: "Drawdown",
    metrics: [
      { key: "max_drawdown_pct",           label: "Max Drawdown",        pct: true  },
      { key: "max_drawdown_duration_days", label: "DD Duration (days)",  pct: false },
      { key: "avg_drawdown_pct",           label: "Avg Drawdown",        pct: true  },
    ],
  },
  {
    label: "Trades",
    metrics: [
      { key: "total_trades",        label: "Total Trades",    pct: false },
      { key: "win_rate_pct",        label: "Win Rate",        pct: true  },
      { key: "profit_factor",       label: "Profit Factor",   pct: false },
      { key: "expectancy_pct",      label: "Expectancy",      pct: true  },
      { key: "avg_hold_days",       label: "Avg Hold (days)", pct: false },
      { key: "consecutive_losses_max", label: "Max Consec. Losses", pct: false },
    ],
  },
  {
    label: "Per-Trade",
    metrics: [
      { key: "avg_win_pct",    label: "Avg Win",    pct: true },
      { key: "avg_loss_pct",   label: "Avg Loss",   pct: true },
      { key: "best_trade_pct", label: "Best Trade", pct: true },
      { key: "worst_trade_pct",label: "Worst Trade",pct: true },
      { key: "avg_mae_pct",    label: "Avg MAE",    pct: true },
      { key: "avg_mfe_pct",    label: "Avg MFE",    pct: true },
    ],
  },
];

function MetricsGrid({ metrics, bench }: { metrics: Record<string, number | null>; bench: Record<string, number | null> }) {
  return (
    <div className="space-y-3">
      {METRIC_GROUPS.map((g) => (
        <div key={g.label} className="bg-surface border border-line rounded-lg p-3">
          <h5 className="label-eyebrow mb-2">{g.label}</h5>
          <div className="grid grid-cols-3 gap-2">
            {g.metrics.map((m) => {
              const val = metrics[m.key];
              const isReturn = m.key.includes("return") || m.key === "cagr_pct";
              const isNeg = val != null && Number(val) < 0;
              const colorClass = isReturn ? (isNeg ? "text-bear" : "text-bull") : "text-foreground";
              return (
                <div key={m.key} className="bg-base rounded-md px-2.5 py-2">
                  <p className="label-eyebrow text-[9px]">{m.label}</p>
                  <p className={cn("text-sm font-semibold", colorClass)}>
                    {val == null ? "—" : `${Number(val).toFixed(2)}${m.pct ? "%" : ""}`}
                  </p>
                  {bench && bench[m.key] != null && (
                    <p className="text-[9px] text-muted-foreground">
                      Bench: {Number(bench[m.key]).toFixed(2)}{m.pct ? "%" : ""}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Equity chart (pure SVG, no charting lib needed)
// ---------------------------------------------------------------------------

function EquityChart({ equity, initialCapital }: { equity: EquityPoint[]; initialCapital: number }) {
  if (equity.length < 2) return null;

  const W = 600; const H = 160; const PAD = { t: 10, r: 10, b: 24, l: 60 };
  const innerW = W - PAD.l - PAD.r;
  const innerH = H - PAD.t - PAD.b;

  const values = equity.map((e) => e.equity);
  const benchValues = equity.map((e) => e.benchmark).filter((v): v is number => v != null);
  const allVals = [...values, ...benchValues, initialCapital];
  const minV = Math.min(...allVals);
  const maxV = Math.max(...allVals);
  const range = maxV - minV || 1;

  const toX = (i: number) => PAD.l + (i / (equity.length - 1)) * innerW;
  const toY = (v: number) => PAD.t + innerH - ((v - minV) / range) * innerH;

  const polyline = equity.map((e, i) => `${toX(i)},${toY(e.equity)}`).join(" ");
  const benchLine = benchValues.length === equity.length
    ? equity.map((e, i) => `${toX(i)},${toY(e.benchmark!)}`).join(" ")
    : null;

  const finalEquity = values[values.length - 1];
  const gain = finalEquity >= initialCapital;

  // Y-axis ticks
  const ticks = [minV, minV + range * 0.5, maxV];

  return (
    <div className="bg-surface border border-line rounded-lg p-3">
      <h5 className="label-eyebrow mb-2">Equity Curve</h5>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" style={{ height: 160 }}>
        {/* Grid */}
        {ticks.map((t, i) => (
          <g key={i}>
            <line x1={PAD.l} y1={toY(t)} x2={W - PAD.r} y2={toY(t)}
              stroke="var(--color-line)" strokeWidth={0.5} />
            <text x={PAD.l - 4} y={toY(t) + 3} textAnchor="end"
              fontSize={8} fill="var(--color-muted-foreground)">
              {t >= 1000 ? `${(t / 1000).toFixed(0)}k` : t.toFixed(0)}
            </text>
          </g>
        ))}
        {/* Benchmark */}
        {benchLine && (
          <polyline points={benchLine} fill="none"
            stroke="var(--color-muted-foreground)" strokeWidth={1} strokeDasharray="3 2" />
        )}
        {/* Equity */}
        <polyline points={polyline} fill="none"
          stroke={gain ? "var(--color-bull)" : "var(--color-bear)"} strokeWidth={1.5} />
      </svg>
      <div className="flex items-center gap-4 mt-1 text-[10px] text-muted-foreground">
        <span className="flex items-center gap-1">
          <span className="inline-block w-4 h-0.5 bg-bull rounded" /> Strategy
        </span>
        {benchLine && (
          <span className="flex items-center gap-1">
            <span className="inline-block w-4 h-0.5 border-t border-dashed border-muted-foreground" /> Benchmark
          </span>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Trade table
// ---------------------------------------------------------------------------

function TradeTable({ trades }: { trades: Trade[] }) {
  const [asc, setAsc]     = useState(false);
  const [col, setCol]     = useState<keyof Trade>("entry_date");
  const [page, setPage]   = useState(0);
  const PER_PAGE = 20;

  const sorted = [...trades].sort((a, b) => {
    const av = a[col] ?? ""; const bv = b[col] ?? "";
    return asc ? (av > bv ? 1 : -1) : (av < bv ? 1 : -1);
  });
  const paged = sorted.slice(page * PER_PAGE, (page + 1) * PER_PAGE);

  const Th = ({ k, label }: { k: keyof Trade; label: string }) => (
    <th
      onClick={() => { if (col === k) setAsc(!asc); else { setCol(k); setAsc(true); } }}
      className="px-2 py-1.5 text-left text-[10px] font-medium text-muted-foreground cursor-pointer hover:text-foreground select-none"
    >
      <div className="flex items-center gap-0.5">
        {label}
        {col === k && (asc
          ? <ChevronUp size={8} />
          : <ChevronDown size={8} />
        )}
      </div>
    </th>
  );

  if (trades.length === 0) return null;

  return (
    <div className="bg-surface border border-line rounded-lg overflow-hidden">
      <div className="px-3 py-2 border-b border-line flex items-center justify-between">
        <h5 className="label-eyebrow">Trade Log ({trades.length} trades)</h5>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead className="bg-base border-b border-line">
            <tr>
              <Th k="symbol"     label="Symbol" />
              <Th k="entry_date" label="Entry" />
              <Th k="exit_date"  label="Exit" />
              <Th k="entry_price"label="Entry $" />
              <Th k="exit_price" label="Exit $" />
              <Th k="qty"        label="Qty" />
              <Th k="pnl"        label="P&L $" />
              <Th k="pnl_pct"    label="P&L %" />
              <Th k="mae_pct"    label="MAE %" />
              <Th k="mfe_pct"    label="MFE %" />
              <Th k="exit_reason"label="Exit reason" />
            </tr>
          </thead>
          <tbody>
            {paged.map((t) => (
              <tr key={t.id} className="border-b border-line hover:bg-surface-raised transition-colors">
                <td className="px-2 py-1.5 font-medium">{t.symbol}</td>
                <td className="px-2 py-1.5 text-muted-foreground">{t.entry_date}</td>
                <td className="px-2 py-1.5 text-muted-foreground">{t.exit_date ?? "—"}</td>
                <td className="px-2 py-1.5">${t.entry_price?.toFixed(2)}</td>
                <td className="px-2 py-1.5">{t.exit_price ? `$${t.exit_price.toFixed(2)}` : "—"}</td>
                <td className="px-2 py-1.5">{t.qty}</td>
                <Pct t={t} k="pnl" prefix="$" />
                <Pct t={t} k="pnl_pct" suffix="%" />
                <td className="px-2 py-1.5 text-muted-foreground">{t.mae_pct != null ? `${t.mae_pct.toFixed(1)}%` : "—"}</td>
                <td className="px-2 py-1.5 text-muted-foreground">{t.mfe_pct != null ? `${t.mfe_pct.toFixed(1)}%` : "—"}</td>
                <td className="px-2 py-1.5 text-muted-foreground capitalize">{t.exit_reason ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {trades.length > PER_PAGE && (
        <div className="px-3 py-2 flex items-center gap-3 text-xs text-muted-foreground border-t border-line">
          <button disabled={page === 0} onClick={() => setPage(page - 1)} className="disabled:opacity-40 hover:text-foreground">←</button>
          <span>Page {page + 1} of {Math.ceil(trades.length / PER_PAGE)}</span>
          <button disabled={(page + 1) * PER_PAGE >= trades.length} onClick={() => setPage(page + 1)} className="disabled:opacity-40 hover:text-foreground">→</button>
        </div>
      )}
    </div>
  );
}

function Pct({ t, k, prefix = "", suffix = "" }: { t: Trade; k: "pnl" | "pnl_pct"; prefix?: string; suffix?: string }) {
  const val = t[k];
  if (val == null) return <td className="px-2 py-1.5 text-muted-foreground">—</td>;
  const pos = Number(val) >= 0;
  return (
    <td className={cn("px-2 py-1.5 font-medium", pos ? "text-bull" : "text-bear")}>
      {pos ? "+" : ""}{prefix}{Number(val).toFixed(2)}{suffix}
    </td>
  );
}
