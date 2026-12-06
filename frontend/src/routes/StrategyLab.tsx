/**
 * Phase 9 — Strategy Lab & Backtesting Engine
 * Main workspace route.  9 sections housed in a split-pane layout.
 *
 * Layout:
 *   Left rail  — Strategy list / template picker
 *   Main panel — tabs: Builder | Backtest Config | Results | Comparison | Research
 */

import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  BookOpen,
  ChevronRight,
  FlaskConical,
  GitCompare,
  LayoutList,
  Play,
  Plus,
  RefreshCw,
  Sparkles,
  TrendingUp,
} from "lucide-react";

import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { TabBar } from "@/components/ui/tabs";
import StrategyList from "@/components/strategy/StrategyList";
import StrategyBuilder from "@/components/strategy/StrategyBuilder";
import BacktestConfig from "@/components/strategy/BacktestConfig";
import BacktestResults from "@/components/strategy/BacktestResults";
import StrategyComparison from "@/components/strategy/StrategyComparison";
import ResearchAssistant from "@/components/strategy/ResearchAssistant";
import ExperimentPanel from "@/components/strategy/ExperimentPanel";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export type Strategy = {
  id: number;
  name: string;
  description: string;
  direction: string;
  entry_logic: string;
  exit_logic: string;
  tags: string[];
  is_active: boolean;
  rules: Rule[];
};

export type Rule = {
  id?: number;
  rule_type: "entry" | "exit" | "filter";
  seq: number;
  left_indicator: string;
  left_params: Record<string, unknown>;
  operator: string;
  right_type: string;
  right_value: number | null;
  right_indicator: string | null;
  right_params: Record<string, unknown>;
  label: string;
};

export type BacktestRun = {
  id: number;
  strategy_id: number | null;
  status: "pending" | "running" | "completed" | "failed";
  symbols: string[];
  start_date: string;
  end_date: string;
  initial_capital: number;
  commission_pct: number;
  slippage_pct: number;
  benchmark_symbol: string | null;
  total_trades: number;
  metrics: Record<string, number | null>;
  risk_metrics: Record<string, unknown>;
  benchmark_metrics: Record<string, number | null>;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  experiment_id: number | null;
};

export type Template = {
  key: string;
  name: string;
  description: string;
  direction: string;
  tags: string[];
};

type Tab = "builder" | "config" | "results" | "comparison" | "research" | "experiments";

const TABS: { id: Tab; label: string; icon: React.ReactNode }[] = [
  { id: "builder",     label: "Strategy Builder",  icon: <LayoutList size={14} /> },
  { id: "config",      label: "Backtest Config",   icon: <Play size={14} /> },
  { id: "results",     label: "Results",            icon: <TrendingUp size={14} /> },
  { id: "comparison",  label: "Compare Runs",       icon: <GitCompare size={14} /> },
  { id: "research",    label: "Research AI",        icon: <Sparkles size={14} /> },
  { id: "experiments", label: "Experiments",        icon: <FlaskConical size={14} /> },
];

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export default function StrategyLab() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [strategies, setStrategies]     = useState<Strategy[]>([]);
  const [templates, setTemplates]       = useState<Template[]>([]);
  const [runs, setRuns]                 = useState<BacktestRun[]>([]);
  const [selectedStrategy, setSelectedStrategy] = useState<Strategy | null>(null);
  const [activeTab, setActiveTab]       = useState<Tab>("builder");
  const [loading, setLoading]           = useState(true);
  const [error, setError]               = useState<string | null>(null);

  // load on mount
  const load = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    setError(null);
    try {
      const [strats, tmpl, runList] = await Promise.all([
        api.get("/strategy-lab/strategies"),
        api.get("/strategy-lab/templates"),
        api.get("/strategy-lab/backtest/runs?limit=100"),
      ]);
      setStrategies(strats.data);
      setTemplates(tmpl.data);
      setRuns(runList.data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load Strategy Lab data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  // restore selected strategy from URL param
  useEffect(() => {
    const sid = searchParams.get("strategy");
    if (sid && strategies.length > 0) {
      const found = strategies.find((s) => s.id === Number(sid));
      if (found) setSelectedStrategy(found);
    }
  }, [searchParams, strategies]);

  const selectStrategy = (s: Strategy | null) => {
    setSelectedStrategy(s);
    if (s) {
      setSearchParams({ strategy: String(s.id) });
      setActiveTab("builder");
    } else {
      setSearchParams({});
    }
  };

  const handleRunCreated = (run: BacktestRun) => {
    setRuns((prev) => [run, ...prev]);
    setActiveTab("results");
  };

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <RefreshCw className="h-5 w-5 animate-spin text-accent" />
        <span className="ml-2 text-sm text-muted-foreground">Loading Strategy Lab…</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="text-center space-y-2">
          <p className="text-sm text-bear">{error}</p>
          <button onClick={() => load()} className="text-xs text-accent hover:underline">Retry</button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-full overflow-hidden">
      {/* ── Left rail ── */}
      <aside className="w-64 shrink-0 border-r border-line flex flex-col bg-surface">
        <div className="p-4 border-b border-line">
          <div className="flex items-center gap-2 mb-3">
            <FlaskConical size={16} className="text-accent" />
            <h2 className="text-sm font-semibold text-foreground">Strategy Lab</h2>
          </div>
          <button
            onClick={() => { selectStrategy(null); setActiveTab("builder"); }}
            className="w-full flex items-center gap-1.5 text-xs text-accent hover:text-accent/80 font-medium"
          >
            <Plus size={12} /> New Strategy
          </button>
        </div>

        <StrategyList
          strategies={strategies}
          selected={selectedStrategy}
          onSelect={selectStrategy}
          onRefresh={() => load(true)}
        />

        {/* Templates section */}
        <div className="p-3 border-t border-line">
          <p className="label-eyebrow mb-2">Templates</p>
          <div className="space-y-1 max-h-48 overflow-y-auto">
            {templates.map((t) => (
              <TemplateRow
                key={t.key}
                template={t}
                onInstantiate={async () => {
                  const res = await api.post(`/strategy-lab/templates/${t.key}/instantiate`);
                  load(true);
                  selectStrategy(res.data);
                }}
              />
            ))}
          </div>
        </div>
      </aside>

      {/* ── Main workspace ── */}
      <main className="flex-1 flex flex-col overflow-hidden">
        {/* Breadcrumb */}
        <div className="px-5 py-3 border-b border-line flex items-center gap-1.5 text-xs text-muted-foreground shrink-0">
          <BookOpen size={12} className="text-accent" />
          <span className="text-accent font-medium">Strategy Lab</span>
          {selectedStrategy && (
            <>
              <ChevronRight size={12} />
              <span className="text-foreground font-medium">{selectedStrategy.name}</span>
            </>
          )}
        </div>

        {/* Tab bar */}
        <TabBar
          tabs={TABS}
          active={activeTab}
          onChange={setActiveTab}
          ariaLabel="Strategy Lab sections"
          className="bg-surface px-4 pt-2 shrink-0"
        />

        {/* Tab content */}
        <div className="flex-1 overflow-y-auto p-5">
          {activeTab === "builder" && (
            <StrategyBuilder
              strategy={selectedStrategy}
              onSaved={(s) => { load(true); selectStrategy(s); }}
              onDelete={() => { load(true); selectStrategy(null); }}
            />
          )}
          {activeTab === "config" && (
            <BacktestConfig
              strategy={selectedStrategy}
              onRunCreated={handleRunCreated}
            />
          )}
          {activeTab === "results" && (
            <BacktestResults
              runs={runs}
              onRefresh={() => load(true)}
            />
          )}
          {activeTab === "comparison" && (
            <StrategyComparison runs={runs} />
          )}
          {activeTab === "research" && (
            <ResearchAssistant runs={runs} />
          )}
          {activeTab === "experiments" && (
            <ExperimentPanel onRefresh={() => load(true)} />
          )}
        </div>
      </main>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Template row sub-component
// ---------------------------------------------------------------------------

function TemplateRow({
  template,
  onInstantiate,
}: {
  template: Template;
  onInstantiate: () => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  return (
    <button
      onClick={async () => { setBusy(true); await onInstantiate().finally(() => setBusy(false)); }}
      disabled={busy}
      className="w-full text-left px-2 py-1.5 rounded hover:bg-accent-soft text-xs text-foreground hover:text-accent transition-colors flex items-center justify-between group"
    >
      <span className="truncate">{template.name}</span>
      {busy
        ? <RefreshCw size={10} className="animate-spin text-accent shrink-0" />
        : <Plus size={10} className="text-muted-foreground group-hover:text-accent shrink-0" />
      }
    </button>
  );
}
