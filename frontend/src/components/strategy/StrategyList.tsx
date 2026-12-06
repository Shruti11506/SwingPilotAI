/**
 * Left-rail list of saved strategies.
 */
import React, { useState } from "react";
import { RefreshCw, Search } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Strategy } from "@/routes/StrategyLab";

interface Props {
  strategies: Strategy[];
  selected: Strategy | null;
  onSelect: (s: Strategy) => void;
  onRefresh: () => void;
}

export default function StrategyList({ strategies, selected, onSelect, onRefresh }: Props) {
  const [query, setQuery] = useState("");

  const filtered = strategies.filter(
    (s) =>
      s.name.toLowerCase().includes(query.toLowerCase()) ||
      s.tags.some((t) => t.toLowerCase().includes(query.toLowerCase()))
  );

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      {/* Search */}
      <div className="px-3 py-2 border-b border-line">
        <div className="flex items-center gap-1.5 bg-base rounded-md px-2 py-1">
          <Search size={11} className="text-muted-foreground shrink-0" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter strategies…"
            className="flex-1 bg-transparent text-xs text-foreground placeholder:text-muted-foreground outline-none"
          />
        </div>
      </div>

      {/* List */}
      <div className="flex-1 overflow-y-auto py-1">
        {filtered.length === 0 ? (
          <p className="text-xs text-muted-foreground px-4 py-3">
            {query ? "No matches." : "No strategies yet — create one or use a template."}
          </p>
        ) : (
          filtered.map((s) => (
            <button
              key={s.id}
              onClick={() => onSelect(s)}
              className={cn(
                "w-full text-left px-3 py-2.5 flex flex-col gap-0.5 transition-colors hover:-translate-y-0.5 hover:shadow-sm transition-all duration-200",
                selected?.id === s.id
                  ? "bg-accent-soft border-r-2 border-accent"
                  : "hover:bg-surface-raised"
              )}
            >
              <span className="text-xs font-medium text-foreground truncate">{s.name}</span>
              <span className="text-[10px] text-muted-foreground capitalize">
                {s.direction} · {s.entry_logic}
              </span>
              {s.tags.length > 0 && (
                <div className="flex gap-1 flex-wrap mt-0.5">
                  {s.tags.slice(0, 3).map((t) => (
                    <span key={t} className="text-[9px] px-1.5 py-0.5 rounded-full bg-accent-soft text-accent font-medium">
                      {t}
                    </span>
                  ))}
                </div>
              )}
            </button>
          ))
        )}
      </div>

      <div className="px-3 py-2 border-t border-line">
        <button
          onClick={onRefresh}
          className="flex items-center gap-1 text-[10px] text-muted-foreground hover:text-foreground transition-colors"
        >
          <RefreshCw size={10} /> Refresh
        </button>
      </div>
    </div>
  );
}
