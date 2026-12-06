/**
 * Phase 9 — Backtest Configuration Panel
 * Collects run parameters; submits to POST /strategy-lab/backtest/runs (async).
 * Engine fills at next-session-open — no look-ahead, no synthetic data.
 */
import React, { useState } from "react";
import { AlertCircle, Play, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import type { BacktestRun, Strategy } from "@/routes/StrategyLab";

interface Props {
  strategy: Strategy | null;
  onRunCreated: (run: BacktestRun) => void;
}

export default function BacktestConfig({ strategy, onRunCreated }: Props) {
  // form state
  const [symbols, setSymbols]       = useState("AAPL, MSFT, GOOGL");
  const [startDate, setStartDate]   = useState("2020-01-01");
  const [endDate, setEndDate]       = useState("2024-12-31");
  const [capital, setCapital]       = useState("100000");
  const [commission, setCommission] = useState("0.1");
  const [slippage, setSlippage]     = useState("0.1");
  const [benchmark, setBenchmark]   = useState("SPY");
  const [sizing, setSizing]         = useState("fixed_pct");
  const [sizePct, setSizePct]       = useState("10");
  const [maxPos, setMaxPos]         = useState("10");

  const [busy, setBusy]   = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    setError(null);
    const symList = symbols.split(",").map((s) => s.trim().toUpperCase()).filter(Boolean);
    if (symList.length === 0) { setError("Enter at least one symbol."); return; }
    if (!strategy) { setError("Select a strategy first (or build one in the Strategy Builder tab)."); return; }

    setBusy(true);
    try {
      const payload = {
        strategy_id: strategy.id,
        symbols: symList,
        start_date: startDate,
        end_date: endDate,
        initial_capital: Number(capital),
        commission_pct: Number(commission) / 100,
        slippage_pct: Number(slippage) / 100,
        benchmark_symbol: benchmark.trim().toUpperCase() || null,
        position_sizing: sizing,
        position_size_pct: Number(sizePct) / 100,
        max_open_positions: Number(maxPos),
      };
      const res = await api.post("/strategy-lab/backtest/runs", payload);
      onRunCreated(res.data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to start backtest.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-5">
      <div>
        <h3 className="text-base font-semibold text-foreground">Backtest Configuration</h3>
        <p className="text-xs text-muted-foreground mt-0.5">
          Runs use real OHLCV data only. Signals fire on close; fills execute at next-session open.
          No look-ahead bias, no synthetic candles.
        </p>
      </div>

      {!strategy && (
        <div className="bg-amber-50 border border-amber-200 text-amber-800 text-xs rounded-md px-3 py-2 flex items-center gap-2">
          <AlertCircle size={12} className="shrink-0" />
          No strategy selected. Choose one from the left rail or build a new one.
        </div>
      )}

      {error && (
        <div className="bg-bear/10 border border-bear/20 text-bear text-xs rounded-md px-3 py-2 flex items-center gap-2">
          <AlertCircle size={12} /> {error}
        </div>
      )}

      {/* Universe */}
      <Card title="Universe">
        <FieldRow label="Symbols (comma-separated)">
          <input
            value={symbols}
            onChange={(e) => setSymbols(e.target.value)}
            placeholder="AAPL, MSFT, GOOGL"
            className="field"
          />
        </FieldRow>
        <FieldRow label="Benchmark symbol">
          <input
            value={benchmark}
            onChange={(e) => setBenchmark(e.target.value)}
            placeholder="SPY"
            className="field"
          />
        </FieldRow>
      </Card>

      {/* Period */}
      <Card title="Period">
        <div className="grid grid-cols-2 gap-3">
          <FieldRow label="Start date">
            <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="field" />
          </FieldRow>
          <FieldRow label="End date">
            <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="field" />
          </FieldRow>
        </div>
      </Card>

      {/* Capital & costs */}
      <Card title="Capital & Costs">
        <div className="grid grid-cols-3 gap-3">
          <FieldRow label="Initial capital ($)">
            <input type="number" value={capital} onChange={(e) => setCapital(e.target.value)} className="field" min={1} />
          </FieldRow>
          <FieldRow label="Commission (%)">
            <input type="number" value={commission} onChange={(e) => setCommission(e.target.value)} className="field" step={0.01} min={0} />
          </FieldRow>
          <FieldRow label="Slippage (%)">
            <input type="number" value={slippage} onChange={(e) => setSlippage(e.target.value)} className="field" step={0.01} min={0} />
          </FieldRow>
        </div>
      </Card>

      {/* Position sizing */}
      <Card title="Position Sizing">
        <div className="grid grid-cols-3 gap-3">
          <FieldRow label="Method">
            <select value={sizing} onChange={(e) => setSizing(e.target.value)} className="field">
              <option value="fixed_pct">Fixed % of equity</option>
              <option value="equal_weight">Equal weight</option>
            </select>
          </FieldRow>
          <FieldRow label="Size per position (%)">
            <input type="number" value={sizePct} onChange={(e) => setSizePct(e.target.value)} className="field" min={1} max={100} />
          </FieldRow>
          <FieldRow label="Max open positions">
            <input type="number" value={maxPos} onChange={(e) => setMaxPos(e.target.value)} className="field" min={1} />
          </FieldRow>
        </div>
      </Card>

      {/* Notes */}
      <div className="bg-surface-raised border border-line rounded-md px-3 py-2.5 text-xs text-muted-foreground space-y-1">
        <p className="font-medium text-foreground">What happens next</p>
        <p>1. Run is queued (status: pending → running).</p>
        <p>2. Real OHLCV data is fetched from Yahoo Finance.</p>
        <p>3. The deterministic engine processes each day in order. No future data is used.</p>
        <p>4. Results appear in the Results tab. Poll for status updates.</p>
        <p className="text-bear font-medium mt-1">
          ⚠️ Backtest trades are SIMULATED and completely separate from your live portfolio.
        </p>
      </div>

      <button
        onClick={submit}
        disabled={busy || !strategy}
        className="flex items-center gap-2 px-4 py-2 bg-accent text-white text-sm font-medium rounded-md hover:bg-accent/90 transition-colors disabled:opacity-50"
      >
        {busy ? <RefreshCw size={14} className="animate-spin" /> : <Play size={14} />}
        {busy ? "Queuing run…" : "Run Backtest"}
      </button>
    </div>
  );
}

function Card({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="bg-surface border border-line rounded-lg p-4">
      <h4 className="text-xs font-semibold text-foreground mb-3">{title}</h4>
      {children}
    </div>
  );
}

function FieldRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="label-eyebrow mb-1 block">{label}</label>
      {children}
    </div>
  );
}
