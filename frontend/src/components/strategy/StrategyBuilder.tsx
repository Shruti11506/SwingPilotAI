/**
 * Phase 9 — Strategy Builder
 * Visual rule editor — no code execution, no arbitrary eval.
 * Rules are structured JSON consumed by the deterministic engine.
 */
import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  ChevronDown,
  Grip,
  Plus,
  RefreshCw,
  Save,
  Trash2,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { Rule, Strategy } from "@/routes/StrategyLab";

// ---------------------------------------------------------------------------
// Indicator / operator metadata (fetched from /indicators)
// ---------------------------------------------------------------------------

type IndicatorMeta = {
  name: string;
  label: string;
  params: { name: string; default: number }[];
};

type OperatorMeta = { op: string; label: string };

// ---------------------------------------------------------------------------
// Local draft rule
// ---------------------------------------------------------------------------

type DraftRule = Rule & { _key: string };

function newDraft(type: "entry" | "exit" | "filter", seq: number): DraftRule {
  return {
    _key: `${Date.now()}-${Math.random()}`,
    rule_type: type,
    seq,
    left_indicator: "price_close",
    left_params: {},
    operator: ">",
    right_type: "value",
    right_value: 0,
    right_indicator: null,
    right_params: {},
    label: "",
  };
}

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface Props {
  strategy: Strategy | null;
  onSaved: (s: Strategy) => void;
  onDelete: () => void;
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function StrategyBuilder({ strategy, onSaved, onDelete }: Props) {
  const [indicators, setIndicators] = useState<IndicatorMeta[]>([]);
  const [operators, setOperators]   = useState<OperatorMeta[]>([]);
  const [name, setName]             = useState("");
  const [description, setDesc]      = useState("");
  const [direction, setDirection]   = useState("long");
  const [entryLogic, setEntryLogic] = useState("AND");
  const [exitLogic, setExitLogic]   = useState("AND");
  const [tags, setTags]             = useState("");
  const [entryRules, setEntryRules] = useState<DraftRule[]>([]);
  const [exitRules, setExitRules]   = useState<DraftRule[]>([]);
  const [filterRules, setFilterRules] = useState<DraftRule[]>([]);
  const [saving, setSaving]         = useState(false);
  const [deleting, setDeleting]     = useState(false);
  const [error, setError]           = useState<string | null>(null);

  // load indicator/operator catalog
  useEffect(() => {
    api.get("/strategy-lab/indicators").then((r) => {
      setIndicators(r.data.indicators);
      setOperators(r.data.operators);
    });
  }, []);

  // populate form from selected strategy
  useEffect(() => {
    if (strategy) {
      setName(strategy.name);
      setDesc(strategy.description);
      setDirection(strategy.direction);
      setEntryLogic(strategy.entry_logic);
      setExitLogic(strategy.exit_logic);
      setTags(strategy.tags.join(", "));
      setEntryRules(
        strategy.rules
          .filter((r) => r.rule_type === "entry")
          .map((r) => ({ ...r, _key: `${r.id ?? Math.random()}` }))
      );
      setExitRules(
        strategy.rules
          .filter((r) => r.rule_type === "exit")
          .map((r) => ({ ...r, _key: `${r.id ?? Math.random()}` }))
      );
      setFilterRules(
        strategy.rules
          .filter((r) => r.rule_type === "filter")
          .map((r) => ({ ...r, _key: `${r.id ?? Math.random()}` }))
      );
    } else {
      setName(""); setDesc(""); setDirection("long");
      setEntryLogic("AND"); setExitLogic("AND"); setTags("");
      setEntryRules([]); setExitRules([]); setFilterRules([]);
    }
  }, [strategy]);

  const allRules = [
    ...entryRules.map((r, i) => ({ ...r, seq: i, rule_type: "entry" as const })),
    ...exitRules.map((r, i)  => ({ ...r, seq: i, rule_type: "exit"  as const })),
    ...filterRules.map((r, i) => ({ ...r, seq: i, rule_type: "filter" as const })),
  ];

  const save = async () => {
    if (!name.trim()) { setError("Strategy name is required."); return; }
    setSaving(true); setError(null);
    try {
      const payload = {
        name: name.trim(),
        description,
        direction,
        entry_logic: entryLogic,
        exit_logic: exitLogic,
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
        rules: allRules.map(({ _key: _k, ...r }) => r),
      };
      const res = strategy
        ? await api.put(`/strategy-lab/strategies/${strategy.id}`, payload)
        : await api.post("/strategy-lab/strategies", payload);
      onSaved(res.data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Save failed.");
    } finally {
      setSaving(false);
    }
  };

  const remove = async () => {
    if (!strategy) return;
    setDeleting(true);
    try {
      await api.delete(`/strategy-lab/strategies/${strategy.id}`);
      onDelete();
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-base font-semibold text-foreground">
            {strategy ? "Edit Strategy" : "New Strategy"}
          </h3>
          <p className="text-xs text-muted-foreground mt-0.5">
            Build entry / exit rules using indicators — no code required.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {strategy && (
            <button
              onClick={remove}
              disabled={deleting}
              className="flex items-center gap-1 text-xs text-bear hover:text-bear/80 transition-colors"
            >
              {deleting ? <RefreshCw size={12} className="animate-spin" /> : <Trash2 size={12} />}
              Delete
            </button>
          )}
          <button
            onClick={save}
            disabled={saving}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-accent text-white text-xs font-medium rounded-md hover:bg-accent/90 transition-colors disabled:opacity-50"
          >
            {saving ? <RefreshCw size={12} className="animate-spin" /> : <Save size={12} />}
            {strategy ? "Save Changes" : "Create Strategy"}
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 text-xs text-bear bg-bear/10 border border-bear/20 rounded-md px-3 py-2">
          <AlertCircle size={12} /> {error}
        </div>
      )}

      {/* Meta */}
      <Section title="Strategy Details">
        <div className="grid grid-cols-2 gap-3">
          <div className="col-span-2">
            <label className="label-eyebrow">Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. EMA Crossover Momentum"
              className="field"
            />
          </div>
          <div className="col-span-2">
            <label className="label-eyebrow">Description</label>
            <textarea
              value={description}
              onChange={(e) => setDesc(e.target.value)}
              rows={2}
              placeholder="What does this strategy do?"
              className="field resize-none"
            />
          </div>
          <div>
            <label className="label-eyebrow">Direction</label>
            <Select value={direction} onChange={setDirection} options={[
              { value: "long",  label: "Long only" },
              { value: "short", label: "Short only" },
              { value: "both",  label: "Long & short" },
            ]} />
          </div>
          <div>
            <label className="label-eyebrow">Tags</label>
            <input
              value={tags}
              onChange={(e) => setTags(e.target.value)}
              placeholder="momentum, trend, swing (comma-separated)"
              className="field"
            />
          </div>
        </div>
      </Section>

      {/* Entry rules */}
      <Section title="Entry Rules">
        <div className="mb-2 flex items-center gap-3">
          <span className="text-xs text-muted-foreground">Combine rules with</span>
          <LogicToggle value={entryLogic} onChange={setEntryLogic} />
        </div>
        <RuleGroup
          rules={entryRules}
          onChange={setEntryRules}
          ruleType="entry"
          indicators={indicators}
          operators={operators}
        />
      </Section>

      {/* Exit rules */}
      <Section title="Exit Rules">
        <div className="mb-2 flex items-center gap-3">
          <span className="text-xs text-muted-foreground">Combine rules with</span>
          <LogicToggle value={exitLogic} onChange={setExitLogic} />
        </div>
        <RuleGroup
          rules={exitRules}
          onChange={setExitRules}
          ruleType="exit"
          indicators={indicators}
          operators={operators}
        />
      </Section>

      {/* Filter rules */}
      <Section title="Filter Rules (optional)">
        <p className="text-xs text-muted-foreground mb-2">
          Filters gate entry — a signal is only acted on when ALL filters pass.
        </p>
        <RuleGroup
          rules={filterRules}
          onChange={setFilterRules}
          ruleType="filter"
          indicators={indicators}
          operators={operators}
        />
      </Section>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Sub-components
// ---------------------------------------------------------------------------

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="bg-surface border border-line rounded-lg p-4 space-y-3">
      <h4 className="text-xs font-semibold text-foreground">{title}</h4>
      {children}
    </div>
  );
}

function LogicToggle({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <div className="flex rounded-md overflow-hidden border border-line text-xs">
      {["AND", "OR"].map((v) => (
        <button
          key={v}
          onClick={() => onChange(v)}
          className={cn(
            "px-3 py-1 font-medium transition-colors",
            value === v ? "bg-accent text-white" : "text-muted-foreground hover:text-foreground"
          )}
        >
          {v}
        </button>
      ))}
    </div>
  );
}

function Select({
  value,
  onChange,
  options,
}: {
  value: string;
  onChange: (v: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <div className="relative">
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="field appearance-none pr-7"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
      <ChevronDown size={12} className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground pointer-events-none" />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Rule group
// ---------------------------------------------------------------------------

function RuleGroup({
  rules,
  onChange,
  ruleType,
  indicators,
  operators,
}: {
  rules: DraftRule[];
  onChange: (r: DraftRule[]) => void;
  ruleType: "entry" | "exit" | "filter";
  indicators: IndicatorMeta[];
  operators: OperatorMeta[];
}) {
  const add = () => onChange([...rules, newDraft(ruleType, rules.length)]);
  const remove = (key: string) => onChange(rules.filter((r) => r._key !== key));
  const update = (key: string, patch: Partial<DraftRule>) =>
    onChange(rules.map((r) => (r._key === key ? { ...r, ...patch } : r)));

  return (
    <div className="space-y-2">
      {rules.map((rule, idx) => (
        <RuleRow
          key={rule._key}
          rule={rule}
          idx={idx}
          indicators={indicators}
          operators={operators}
          onUpdate={(patch) => update(rule._key, patch)}
          onRemove={() => remove(rule._key)}
        />
      ))}
      <button
        onClick={add}
        className="flex items-center gap-1 text-xs text-accent hover:text-accent/80 font-medium mt-1"
      >
        <Plus size={12} /> Add rule
      </button>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Individual rule row
// ---------------------------------------------------------------------------

function RuleRow({
  rule,
  idx,
  indicators,
  operators,
  onUpdate,
  onRemove,
}: {
  rule: DraftRule;
  idx: number;
  indicators: IndicatorMeta[];
  operators: OperatorMeta[];
  onUpdate: (patch: Partial<DraftRule>) => void;
  onRemove: () => void;
}) {
  const leftMeta = indicators.find((i) => i.name === rule.left_indicator);

  return (
    <div className="flex items-start gap-2 bg-base rounded-md p-2.5 group">
      <Grip size={12} className="text-muted-foreground mt-2 shrink-0 cursor-grab" />
      <span className="text-[10px] text-muted-foreground mt-2 w-4 shrink-0">{idx + 1}</span>

      {/* Left side — indicator */}
      <div className="flex-1 grid grid-cols-2 gap-2">
        <div>
          <label className="label-eyebrow text-[9px]">Indicator</label>
          <select
            value={rule.left_indicator}
            onChange={(e) => onUpdate({ left_indicator: e.target.value, left_params: {} })}
            className="field text-xs py-1"
          >
            {indicators.map((i) => (
              <option key={i.name} value={i.name}>{i.label}</option>
            ))}
          </select>
        </div>

        {/* Params */}
        {leftMeta && leftMeta.params.length > 0 && (
          <div>
            <label className="label-eyebrow text-[9px]">
              {leftMeta.params.map((p) => p.name).join(" / ")}
            </label>
            <div className="flex gap-1">
              {leftMeta.params.map((p) => (
                <input
                  key={p.name}
                  type="number"
                  value={(rule.left_params[p.name] as number) ?? p.default}
                  onChange={(e) =>
                    onUpdate({ left_params: { ...rule.left_params, [p.name]: Number(e.target.value) } })
                  }
                  className="field text-xs py-1 w-16"
                />
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Operator */}
      <div className="w-32 shrink-0">
        <label className="label-eyebrow text-[9px]">Operator</label>
        <select
          value={rule.operator}
          onChange={(e) => onUpdate({ operator: e.target.value })}
          className="field text-xs py-1"
        >
          {operators.map((o) => (
            <option key={o.op} value={o.op}>{o.label}</option>
          ))}
        </select>
      </div>

      {/* Right side */}
      <div className="w-32 shrink-0">
        <label className="label-eyebrow text-[9px]">Right side</label>
        <div className="flex gap-1">
          <select
            value={rule.right_type}
            onChange={(e) => onUpdate({ right_type: e.target.value })}
            className="field text-xs py-1 w-20"
          >
            <option value="value">Value</option>
            <option value="indicator">Indicator</option>
          </select>
          {rule.right_type === "value" ? (
            <input
              type="number"
              value={rule.right_value ?? 0}
              onChange={(e) => onUpdate({ right_value: Number(e.target.value) })}
              className="field text-xs py-1 w-16"
            />
          ) : (
            <select
              value={rule.right_indicator ?? ""}
              onChange={(e) => onUpdate({ right_indicator: e.target.value })}
              className="field text-xs py-1 flex-1"
            >
              {indicators.map((i) => (
                <option key={i.name} value={i.name}>{i.label}</option>
              ))}
            </select>
          )}
        </div>
      </div>

      {/* Label */}
      <div className="w-24 shrink-0">
        <label className="label-eyebrow text-[9px]">Label</label>
        <input
          value={rule.label}
          onChange={(e) => onUpdate({ label: e.target.value })}
          placeholder="optional"
          className="field text-xs py-1"
        />
      </div>

      <button
        onClick={onRemove}
        className="mt-5 text-muted-foreground hover:text-bear transition-colors shrink-0"
      >
        <X size={12} />
      </button>
    </div>
  );
}
