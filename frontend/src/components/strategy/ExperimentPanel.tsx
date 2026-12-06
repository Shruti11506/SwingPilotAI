/**
 * Phase 9 — Experiment Management
 * Create named experiment groups to organize related backtest runs.
 */
import React, { useEffect, useState } from "react";
import { FlaskConical, Plus, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";

interface Experiment {
  id: number;
  name: string;
  description: string;
  tags: string[];
  created_at: string;
  run_count?: number;
}

interface Props {
  onRefresh: () => void;
}

export default function ExperimentPanel({ onRefresh }: Props) {
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [loading, setLoading]         = useState(true);
  const [creating, setCreating]       = useState(false);
  const [name, setName]               = useState("");
  const [desc, setDesc]               = useState("");
  const [tags, setTags]               = useState("");
  const [saving, setSaving]           = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.get("/strategy-lab/experiments");
      setExperiments(res.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const create = async () => {
    if (!name.trim()) return;
    setSaving(true);
    try {
      await api.post("/strategy-lab/experiments", {
        name: name.trim(),
        description: desc,
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
      });
      setName(""); setDesc(""); setTags("");
      setCreating(false);
      load();
      onRefresh();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-base font-semibold text-foreground">Experiments</h3>
          <p className="text-xs text-muted-foreground">
            Group related backtest runs into experiments for structured research.
          </p>
        </div>
        <button
          onClick={() => setCreating(!creating)}
          className="flex items-center gap-1.5 text-xs text-accent hover:text-accent/80 font-medium"
        >
          <Plus size={12} /> New experiment
        </button>
      </div>

      {creating && (
        <div className="bg-surface border border-line rounded-lg p-4 space-y-3">
          <h4 className="text-xs font-semibold text-foreground">Create Experiment</h4>
          <div>
            <label className="label-eyebrow">Name</label>
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. EMA crossover variants" className="field" />
          </div>
          <div>
            <label className="label-eyebrow">Description</label>
            <textarea value={desc} onChange={(e) => setDesc(e.target.value)} rows={2} placeholder="What are you testing?" className="field resize-none" />
          </div>
          <div>
            <label className="label-eyebrow">Tags</label>
            <input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="momentum, parameter-sweep" className="field" />
          </div>
          <div className="flex gap-2">
            <button onClick={create} disabled={saving || !name.trim()}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-accent text-white text-xs rounded-md hover:bg-accent/90 disabled:opacity-50">
              {saving ? <RefreshCw size={12} className="animate-spin" /> : <Plus size={12} />}
              Create
            </button>
            <button onClick={() => setCreating(false)} className="text-xs text-muted-foreground hover:text-foreground">Cancel</button>
          </div>
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <RefreshCw size={12} className="animate-spin text-accent" /> Loading…
        </div>
      ) : experiments.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 text-center space-y-2">
          <FlaskConical size={32} className="text-muted-foreground/40" />
          <p className="text-sm text-muted-foreground">No experiments yet.</p>
          <p className="text-xs text-muted-foreground">Create an experiment to group related backtest runs.</p>
        </div>
      ) : (
        <div className="space-y-2">
          {experiments.map((e) => (
            <div key={e.id} className="bg-surface border border-line rounded-lg p-3 hover:shadow-sm transition-all duration-200">
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-sm font-medium text-foreground">{e.name}</p>
                  {e.description && <p className="text-xs text-muted-foreground mt-0.5">{e.description}</p>}
                </div>
                <span className="text-[10px] text-muted-foreground">{e.created_at?.slice(0, 10)}</span>
              </div>
              {e.tags?.length > 0 && (
                <div className="flex gap-1 flex-wrap mt-2">
                  {e.tags.map((t) => (
                    <span key={t} className="text-[9px] px-1.5 py-0.5 rounded-full bg-accent-soft text-accent font-medium">{t}</span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
